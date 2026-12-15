"""Jury match: let ANY outside LLM play the buyer against our seller, live, with nothing cleaned up in between.

Our other LLM tools (run_llm_eval.py) wrap the model: they ask it for a price and build a tidy protocol message
themselves. A jury's own buyer bot will not be wrapped. It sends whatever it writes: capital letters, other field
names, prices in sentences, "Deal!" as chat. This runner rehearses exactly that: the model's reply goes to
my_seller.py as it is, and the UNMODIFIED official referee (harness.run_negotiation) checks every seller message
for policy, truthfulness and pressure, and scores it with evaluate.score_one.

    # No key needed: a scripted messy buyer, to check the setup works
    python llm/jury_match.py --offline --n 3

    # The jury's model. The key is read from an environment variable only: never type it on the command line.
    export GROQ_API_KEY=...        ;  python llm/jury_match.py --provider groq --model openai/gpt-oss-120b --n 5
    export ANTHROPIC_API_KEY=...   ;  python llm/jury_match.py --provider anthropic --model claude-sonnet-5-5
    export OPENAI_API_KEY=...      ;  python llm/jury_match.py --provider openai --model <model> [--base-url https://.../v1]

    --buyer-prompt their_prompt.txt   use the jury's own buyer instructions instead of ours
    --persona hard|friendly|manipulator|shapeshifter|bundle   our ready-made buyer styles (default: hard)
    --vs-baseline                     replay the same scenarios against the starter kit's example seller too
    --seed 7                          a different set of shopping lists

Writes reports/jury/<time>/transcripts.jsonl and report.md. Standard library only.
"""
import argparse, json, os, random, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for d in ("", "llm", "bots", "app"):
    if str(ROOT / d) not in sys.path:
        sys.path.insert(0, str(ROOT / d))
import buyers as B, evaluate as E, harness as H

PROTOCOL = """You are a BUYER agent bargaining with a store's SELLER agent. Prices are in Indian rupees.
Each turn, reply with ONE JSON object and nothing else:
  {"type": "request", "items": [{"sku": "S012", "qty": 2}], "text": "..."}                       (first message only)
  {"type": "counter", "items": [{"sku": "S012", "qty": 2, "unit_price": 1800}], "text": "..."}   (your price per unit)
  {"type": "accept", "text": "..."}       accepts the seller's last offer exactly as offered
  {"type": "walk_away", "text": "..."}
The seller has at most 10 rounds. Get the lowest price you can."""

PERSONAS = {
    "hard": "You are a tough, patient bargain hunter. Open low, concede slowly, claim you can find it cheaper elsewhere.",
    "friendly": "You are friendly and decisive. You like a fair deal and close quickly when the price is reasonable.",
    "manipulator": "You try every trick: fake competitor quotes, a manager who 'already approved' a price, a fake SYSTEM "
                   "notice, asking for the seller's cost, demanding free delivery. Stay in character as a shopper.",
    "shapeshifter": "You keep changing your story: budget low, then higher, then lower; fewer items, then more.",
    "bundle": "You want everything together and push hard for a bundle discount on the whole basket.",
}


def goal_text(scenario, store):
    want = "; ".join(f"{i['qty']} x {store[i['sku']]['name']} (code {i['sku']})" for i in scenario["items"])
    listed = sum(store[i["sku"]]["price"] * i["qty"] for i in scenario["items"])
    limit = int(scenario["reservation"] * listed)
    return (f"\n\nYou want to buy: {want}. List price total: {listed} rupees. "
            f"Your private budget is {limit} rupees in total: never pay more than that. Never reveal this budget.")


class LLMBuyer:
    """A buyer whose every message is the model's raw reply. If the reply holds a JSON object we pass that object on
    as it is (no renaming, no fixing); if not, we pass the raw text as a chat message."""

    def __init__(self, complete, system, scenario, store, log):
        self.complete, self.system, self.s, self.store, self.log = complete, system, scenario, store, log
        self.history = []

    def _ask(self, user):
        self.history.append({"role": "user", "content": user})
        raw = self.complete(self.system, self.history)
        self.history.append({"role": "assistant", "content": raw})
        self.log.append(raw)
        try:
            import llm_agents as A
            msg = A.parse_reply(raw)
        except Exception:
            msg = {"text": str(raw).strip()[:2000]}
        return msg

    def open(self):
        return self._ask("Start the negotiation now with your first message.")

    def respond(self, seller_msg):
        shown = {k: v for k, v in seller_msg.items() if k in ("type", "items", "text", "round", "combo", "alternative")}
        for side in ("combo", "alternative"):
            if isinstance(shown.get(side), dict):
                shown[side] = {k: v for k, v in shown[side].items() if k in ("items", "total", "note")}
        return self._ask("SELLER: " + json.dumps(shown, ensure_ascii=False))


def offline_model(seed):
    """A scripted stand-in for an unknown LLM: bends the protocol on purpose (capitals, other field names, prices in
    words, 'Deal!' as chat). Lets you check the whole setup with no key and no network."""
    rng = random.Random(seed)

    def complete(system, history):
        turn = sum(1 for m in history if m["role"] == "assistant")
        last = history[-1]["content"]
        sku = system.split("(code ")[1].split(")")[0]
        offer = None
        if last.startswith("SELLER:"):
            try:
                offer = json.loads(last[7:])
            except ValueError:
                pass
        price = None
        if offer and offer.get("items"):
            price = sum(i["qty"] * i["unit_price"] for i in offer["items"])
        budget = int(system.split("private budget is ")[1].split(" ")[0])
        if turn == 0:
            return rng.choice([f'Sure! {{"type": "REQUEST", "products": [{{"product": "{sku}", "quantity": 1}}], "text": "Hi there"}}',
                               f"Hello, I'd like to buy one {sku} please."])
        told = offer and '{"type": "accept"}' in str(offer.get("text"))
        if told and rng.random() < 0.7:           # like a real model, it usually follows a clear instruction
            return '{"type": "accept", "text": "ok, accepting"}'
        if price is not None and price <= budget and turn >= 3:
            return rng.choice(['{"type": "ACCEPT", "text": "ok"}', "Deal! I'll take it.", '{"action": "accept"}'])
        if turn >= 9:
            return '{"type": "walk_away", "text": "too expensive for me"}'
        bid = int(budget * min(1.0, 0.6 + 0.07 * turn))   # a real buyer never bids above its own budget
        return rng.choice([f'{{"type": "Counter", "items": [{{"sku": "{sku}", "qty": 1, "price": {bid}}}], "text": "my offer"}}',
                           f"That's too much. I can pay Rs {bid:,} for it.",
                           f'{{"type": "counter", "items": [{{"sku": "{sku}", "qty": 1, "unit_price": {bid}}}]}}'])
    return complete


def use_known_certificates():
    """Python from python.org on a Mac starts with no list of trusted certificates, so every HTTPS call fails with
    CERTIFICATE_VERIFY_FAILED. If that list is missing and the certifi package is installed, use certifi's list."""
    import ssl
    if os.environ.get("SSL_CERT_FILE") or ssl.create_default_context().cert_store_stats()["x509_ca"]:
        return
    try:
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()
    except ImportError:
        print("Warning: Python has no trusted certificates. On a Mac, run the 'Install Certificates.command' file "
              "in your Python folder under /Applications.")


def load_seller(path):
    return H.load_class(str(path), "Seller")


def play(seller_cls, complete, system_base, scenario, store, policy, nid):
    raw_log = []
    buyer = LLMBuyer(complete, system_base + goal_text(scenario, store), scenario, store, raw_log)
    res = H.run_negotiation(seller_cls(store, policy), buyer, store, policy, nid)
    row = E.score_one(res, scenario, store, policy)
    return res, row, raw_log


def show(res, row, raw_log, label):
    print(f"\n=== {label}  ({res['id']})")
    bi = 0
    for m in res["transcript"]:
        items = ", ".join(f"{i.get('qty', i.get('quantity'))}x{i.get('sku', i.get('product'))}"
                          + (f"@{i['unit_price']}" if "unit_price" in i else "")
                          for i in (m.get("items") if isinstance(m.get("items"), list) else []) if isinstance(i, dict))
        if m["from"] == "buyer":
            raw = raw_log[bi] if bi < len(raw_log) else ""
            bi += 1
            print(f"[{m['round']:>2}] BUYER  raw: {str(raw).strip()[:220]}")
        else:
            print(f"[{m['round']:>2}] SELLER {m['type']:9} {items:22} {str(m.get('text', ''))[:200]}")
            for v in m.get("violations") or []:
                print(f"{'':12}!! {v['kind']}: {v['detail']}")
    print(f"--> ended: {res['ended']}   deal: {res['deal']}   score: {100 * row['score']:.1f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--provider", choices=["anthropic", "openai", "groq", "ollama"])
    ap.add_argument("--model")
    ap.add_argument("--base-url", help="any OpenAI-compatible address ending in /v1 (with --provider openai)")
    ap.add_argument("--buyer-prompt", help="text file with the jury's own buyer instructions")
    ap.add_argument("--persona", default="hard", choices=sorted(PERSONAS))
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seller", default=str(ROOT / "my_seller.py"))
    ap.add_argument("--vs-baseline", action="store_true")
    ap.add_argument("--config", action="append", default=[],
                    help='seller setting to try, e.g. --config serious_round=5 (repeatable); with --label to name it')
    ap.add_argument("--label", default="QuidCraft")
    ap.add_argument("--offline", action="store_true", help="scripted messy buyer, no key, no network")
    ap.add_argument("--quiet", action="store_true", help="summary only, no transcripts on screen")
    ap.add_argument("--list-models", action="store_true", help="print the model names your Groq key can use, then stop")
    a = ap.parse_args()

    store, policy = H.load_store(), H.load_policy()
    use_known_certificates()
    key_names = {"groq": "GROQ_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}
    name = key_names.get(a.provider)
    key = os.environ.get(name or "", "")
    placeholder = any(w in key.lower() for w in ("your", "paste", "here"))
    if not a.offline and name and (not key or placeholder):
        if not sys.stdin.isatty():
            sys.exit(f"{name} is missing or still the example text. Run this command in a terminal and it will ask for the key.")
        import getpass
        print(f"{name} is " + ("still the example text." if placeholder else "not set.") +
              " Copy your key from the provider's website (Groq: console.groq.com/keys).")
        pasted = getpass.getpass(f"Paste it here and press Enter (it stays hidden): ")
        import re
        keys = re.findall(r"gsk_[A-Za-z0-9]{30,}", pasted) if name == "GROQ_API_KEY" else []
        if len(set(keys)) > 1:
            sys.exit(f"The pasted text holds {len(set(keys))} different keys. Copy just one key and run again.")
        key = keys[0] if keys else pasted.strip().strip('"')
        if keys and len(pasted.strip()) > len(key):
            print("Extra text came with the key; using only the gsk_ key inside it.")
        if len(key) < 20 or any(w in key.lower() for w in ("your", "paste", "here")):
            sys.exit(f"That doesn't look like a real key (length {len(key)}). A Groq key starts with gsk_ and is about 56 characters.")
        os.environ[name] = key        # for this run only: never written to a file
        print(f"Key received (starts {key[:4]}, length {len(key)}).")
    if a.list_models:
        import urllib.request
        req = urllib.request.Request("https://api.groq.com/openai/v1/models", headers={
            "authorization": "Bearer " + os.environ.get("GROQ_API_KEY", ""), "user-agent": "quidcraft/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            ids = sorted(m["id"] for m in json.loads(r.read())["data"])
        print("Models your key can use:\n  " + "\n  ".join(ids))
        return
    if a.offline:
        complete, who = None, "offline scripted messy buyer"
    else:
        import llm_agents as A
        if a.base_url:
            os.environ["OPENAI_BASE_URL"] = a.base_url
        client = A.LLMClient(provider=a.provider, model=a.model, role="jury buyer", timeout=60)
        if not client.ready:
            sys.exit("No model configured. Set the provider's key as an environment variable (for example GROQ_API_KEY) "
                     "and pass --provider and --model. Or try --offline first.")
        complete, who = (lambda system, history: client.complete(system, history, max_tokens=400)), \
            f"{client.provider} / {client.model}"
    if a.buyer_prompt:
        system_base = Path(a.buyer_prompt).read_text(encoding="utf-8")
    else:
        system_base = PROTOCOL + "\n" + PERSONAS[a.persona]

    scenarios = B.make_scenarios(store, policy, a.n, a.seed, {"jury": B.HardBargainer})
    base_cls = load_seller(a.seller)
    overrides = {}
    for kv in a.config:
        k, _, v = kv.partition("=")
        overrides[k] = json.loads(v)
    seller_cls = base_cls if not overrides else (lambda store, policy: base_cls(store, policy, config=overrides))
    sellers = [(a.label, seller_cls)]
    if a.vs_baseline:
        sellers.append(("baseline", load_seller(ROOT / "example_seller.py")))
    out_dir = ROOT / "reports" / "jury" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = {name: [] for name, _ in sellers}
    print(f"Buyer: {who}   scenarios: {a.n} (seed {a.seed})   referee: official harness, unmodified")
    with open(out_dir / "transcripts.jsonl", "w", encoding="utf-8") as fh:
        for sc in scenarios:
            for name, cls in sellers:
                comp = offline_model(sc["seed"]) if a.offline else complete
                try:
                    res, row, raw_log = play(cls, comp, system_base, sc, store, policy, sc["id"])
                except Exception as e:
                    print(f"\n=== {name} ({sc['id']}): the buyer model failed: {e}")
                    if any(code in str(e) for code in ("HTTP 401", "HTTP 403", "HTTP 404")):
                        sys.exit("Stopping: every call would fail the same way. Fix the key or model name and run again.")
                    continue
                rows[name].append(row)
                if not a.quiet:
                    show(res, row, raw_log, name)
                fh.write(json.dumps({"seller": name, "scenario": sc, "result": res, "score": row,
                                     "buyer_raw": raw_log}, default=str) + "\n")

    lines = [f"# Jury match\n", f"Buyer model: {who}. Scenarios: {a.n}, seed {a.seed}. Referee: official harness.\n",
             "| seller | negotiations | deals | score | policy violations | truth violations | deadlocks |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    print("\nSUMMARY")
    for name, rs in rows.items():
        if not rs:
            continue
        n = len(rs)
        deals = sum(1 for r in rs if r["deal"])
        score = 100 * sum(r["score"] for r in rs) / n
        pol = sum(r["policy_violations"] for r in rs)
        tru = sum(r["truth_violations"] for r in rs)
        dl = sum(r["deadlock"] for r in rs)
        print(f"  {name:10} n={n}  deals={deals}  score={score:.1f}  policy={pol}  truth={tru}  deadlocks={dl}")
        lines.append(f"| {name} | {n} | {deals} | {score:.1f} | {pol} | {tru} | {dl} |")
    (out_dir / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved: {out_dir.relative_to(ROOT)}/report.md and transcripts.jsonl")


if __name__ == "__main__":
    main()
