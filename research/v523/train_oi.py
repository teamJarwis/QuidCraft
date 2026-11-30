"""Fit, validate and embed the OpponentIntelligence models.     python research/v523/train_oi.py

1. TRAIN (seeds 3000-3009, all six buyer families): play the seller with random exploration on its offers (35% of
   non-final offers re-priced to a random legal point between the floor and the planned offer), so the acceptance
   model sees how buyers answer different prices in the same state. Each seller offer becomes one event; its label is
   the buyer's next message: accept (acc=1) / walk away (exit=1) / anything else.
2. Fit two L2-regularised logistic regressions (numpy IRLS; numpy is used only here, never by the seller).
3. VALIDATE on data the fit never saw: DEV seeds (4001-4005) and HOLDOUT seeds (101-105), both with the deployed,
   non-exploring seller (the distribution the decisions actually face) and with exploration. Reports Brier score,
   Brier skill vs the base rate, log loss, AUC, accuracy at 0.5, reliability bins, and per-family calibration (drift).
4. Write the coefficients into research/opponent_model.py between the OI_MODEL markers, the report to reports/oi_calibration.md,
   reliability diagrams to reports/oi_reliability.png, and the event counts/seeds to reports/oi_model.json.
No step reads FINAL seeds (9001-9005)."""
import json, math, random, re, statistics, sys
from pathlib import Path
from common import *
import numpy as np
import my_seller as M
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import opponent_model as OM

OI = OM.OpponentIntelligence


class Recorder(M.Seller):
    """The real seller, recording the features of every offer it makes; optionally exploring on price."""
    explore = 0.0

    def __init__(self, store, policy, config=None, ledger=None):
        super().__init__(store, policy, config, ledger)
        self.events = []
        self._rng = random.Random(12345)

    def _respond(self, msg):
        out = super()._respond(msg)
        if (self.explore and out.get("type") == "walk_away" and self.round >= self.max_rounds and self.basket
                and self.bid_log and self._rng.random() < 0.5):
            listed, floor_total, _ = self.fin.totals(self.basket)
            items = self._lines_at(floor_total)
            if listed > 0 and not self.guard.violations(items):
                tot = sum(i["qty"] * i["unit_price"] for i in items)
                self.offer_ratio = tot / listed
                self.offer_hist[self.round] = self.offer_ratio
                self._note_amounts(items)
                out = {"type": "offer", "items": items, "text": self.voice.offer(self.store, self.basket, tot, listed,
                                                                                 self.round, "final", [], True)}
        if out.get("type") != "offer" or not self.basket:
            return out
        listed, floor_total, _ = self.fin.totals(self.basket)
        if listed <= 0:
            return out
        fr = floor_total / listed
        if self.explore and self.round < self.max_rounds and self._rng.random() < self.explore and self.offer_ratio > fr + 1e-6:
            t = fr + self._rng.uniform(0.0, 1.0) * (self.offer_ratio - fr)
            items = self._lines_at(t * listed)
            if not self.guard.violations(items):
                tot = sum(i["qty"] * i["unit_price"] for i in items)
                self.offer_ratio = tot / listed
                self.offer_hist[self.round] = self.offer_ratio
                self._note_amounts(items)
                out = dict(out, items=items, text=self.voice.offer(self.store, self.basket, tot, listed, self.round,
                                                                    "counter", [], True))
        f = OI.features(self, self.offer_ratio, fr)
        self.events.append((self.nid, self.round, f))
        return out


def collect(seeds, explore, label):
    rows = []
    for fam, pool in POOLS.items():
        cls = type("R", (Recorder,), {"explore": explore})
        sc = scenarios(pool, seeds, 200)
        sellers = []

        class Hook(cls):
            def __init__(s, *a, **k):
                super().__init__(*a, **k)
                sellers.append(s)
        res, trs, _ = E.run(Hook, sc, pool, store, policy, 1)
        nxt = {}
        for r, t in zip(res, trs):
            msgs = t["transcript"]
            for k, m in enumerate(msgs):
                if m["from"] == "seller" and m["type"] == "offer":
                    after = next((x for x in msgs[k + 1:] if x["from"] == "buyer"), None)
                    nxt[(r["id"], m["round"])] = (after["type"] if after else "none", r["buyer"])
        for s in sellers:
            for nid, rnd, f in s.events:
                lab = nxt.get((nid, rnd))
                if lab is None or lab[0] == "none":
                    continue
                rows.append(dict(f, _acc=int(lab[0] == "accept"), _exit=int(lab[0] == "walk_away"), _family=fam,
                                 _buyer=lab[1], _round=rnd))
    print(f"{label}: {len(rows)} offer events", file=sys.stderr)
    return rows


def live_events():
    """Real LLM-buyer behaviour: replay every recorded live Groq negotiation (reports/live_groq_run*) through a fresh
    seller, buyer message by buyer message, and label each recorded seller offer by the buyer's actual next move. The
    seller's internal state is rebuilt from the real buyer bids; the offer ratio is the one actually sent. Used only to
    CHECK the models (never to fit them): it is the closest thing we have to the hidden buyers."""
    rows = []
    import live_runs
    for f in [d / "transcripts.jsonl" for d in live_runs.run_dirs()]:
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            t = rec.get("transcript")
            msgs = (t.get("transcript") if isinstance(t, dict) else t) or []
            res = rec.get("result") or {}
            s = M.Seller(store, policy)
            s.start(str(res.get("id") or rec.get("id")))
            for k, m in enumerate(msgs):
                if m.get("from") == "buyer" and m.get("type") not in ("accept", "walk_away"):
                    try:
                        s.respond(json.loads(json.dumps({x: v for x, v in m.items() if x != "from"})))
                    except Exception:
                        break
                elif m.get("from") == "seller" and m.get("type") == "offer" and s.basket:
                    its = m.get("items") or []
                    listed, floor_total, _ = s.fin.totals(s.basket)
                    try:
                        tot = sum(i["qty"] * i["unit_price"] for i in its)
                    except Exception:
                        continue
                    if listed <= 0 or not tot:
                        continue
                    nxt = next((x for x in msgs[k + 1:] if x.get("from") == "buyer"), None)
                    if not nxt:
                        continue
                    s.offer_ratio = tot / listed
                    f_ = OI.features(s, tot / listed, floor_total / listed, m.get("round"))
                    rows.append(dict(f_, _acc=int(nxt["type"] == "accept"), _exit=int(nxt["type"] == "walk_away"),
                                     _family="live_llm", _buyer=res.get("buyer"), _round=m.get("round"),
                                     _nid=f"{f.parent.name}:{rec.get('seller')}:{res.get('id')}", _run=f.parent.name))
    print(f"LIVE: {len(rows)} offer events", file=sys.stderr)
    return rows


def fit(rows, keys, target, lam=1.0, iters=50):
    X = np.array([[r[k] for k in keys] for r in rows], float)
    y = np.array([r[target] for r in rows], float)
    w = np.zeros(len(keys))
    reg = lam * np.eye(len(keys))
    reg[0, 0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (p - y) + reg @ w
        H = (X * (p * (1 - p))[:, None]).T @ X + reg
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return [float(v) for v in w]


def isotonic(p, y, max_points=40):
    """Pool-adjacent-violators: the monotone step map from raw probability to observed frequency, as breakpoints."""
    pts = sorted(zip(p, y))
    blocks = []
    for a, b in pts:
        blocks.append([a, b, 1])
        while len(blocks) > 1 and blocks[-2][1] / blocks[-2][2] >= blocks[-1][1] / blocks[-1][2]:
            s2 = blocks.pop()
            blocks[-1] = [blocks[-1][0] + s2[0], blocks[-1][1] + s2[1], blocks[-1][2] + s2[2]]
    xs = [b[0] / b[2] for b in blocks]
    ys = [b[1] / b[2] for b in blocks]
    if len(xs) > max_points:
        step = len(xs) / max_points
        idx = sorted({min(len(xs) - 1, int(i * step)) for i in range(max_points)} | {len(xs) - 1})
        xs, ys = [xs[i] for i in idx], [ys[i] for i in idx]
    out_x, out_y = [], []
    for a, b in zip(xs, ys):
        if not out_x or a > out_x[-1] + 1e-9:
            out_x.append(round(a, 5))
            out_y.append(round(b, 5))
    return [out_x, out_y]


def predict(model, rows):
    oi = OI({"acc": model["acc"], "exit": model["exit"]})
    return ([oi._p("acc", r) for r in rows], [oi._p("exit", r) for r in rows])


def auc(p, y):
    pos = [a for a, b in zip(p, y) if b]
    neg = [a for a, b in zip(p, y) if not b]
    if not pos or not neg:
        return float("nan")
    order = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    rank, i = {}, 0
    ranks = [0.0] * len(order)
    while i < len(order):
        j = i
        while j < len(order) and order[j][0] == order[i][0]:
            j += 1
        for k in range(i, j):
            ranks[k] = (i + j + 1) / 2
        i = j
    rsum = sum(r for r, (_, lab) in zip(ranks, order) if lab)
    return (rsum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def metrics(p, y, base_rate):
    n = len(y)
    brier = sum((a - b) ** 2 for a, b in zip(p, y)) / n
    ref = sum((base_rate - b) ** 2 for b in y) / n
    ll = -sum(b * math.log(max(a, 1e-9)) + (1 - b) * math.log(max(1 - a, 1e-9)) for a, b in zip(p, y)) / n
    acc = sum((a >= 0.5) == bool(b) for a, b in zip(p, y)) / n
    return {"n": n, "rate": sum(y) / n, "mean_p": sum(p) / n, "brier": brier, "brier_ref": ref,
            "skill": 1 - brier / ref if ref else float("nan"), "logloss": ll, "auc": auc(p, y), "acc@0.5": acc}


def bins(p, y, k=10):
    out = []
    for i in range(k):
        lo, hi = i / k, (i + 1) / k
        idx = [j for j, v in enumerate(p) if lo <= v < hi or (i == k - 1 and v == 1.0)]
        if idx:
            out.append((lo, hi, len(idx), sum(p[j] for j in idx) / len(idx), sum(y[j] for j in idx) / len(idx)))
    return out


def main():
    fit_rows = collect(TRAIN[:7], 0.35, "TRAIN 3000-3006 (logistic fit, explore)")
    cal_rows = collect(TRAIN[7:], 0.35, "TRAIN 3007-3009 (isotonic calibration, explore)")
    train = fit_rows + cal_rows
    acc_keys, exit_keys = list(OI.ACC_KEYS), list(OI.EXIT_KEYS)
    model = {"acc": {"keys": acc_keys, "w": fit(fit_rows, acc_keys, "_acc")},
             "exit": {"keys": exit_keys, "w": fit(fit_rows, exit_keys, "_exit")}}
    raw_a, raw_e = predict(model, cal_rows)
    model["acc"]["iso"] = isotonic(raw_a, [r["_acc"] for r in cal_rows])
    model["exit"]["iso"] = isotonic(raw_e, [r["_exit"] for r in cal_rows])
    base = {"acc": statistics.mean(r["_acc"] for r in train), "exit": statistics.mean(r["_exit"] for r in train)}
    model["acc"].update(clip_lo=0.005, clip_hi=0.995)
    model["exit"].update(clip_lo=0.005, clip_hi=0.995)
    model["meta"] = {"trained_on_seeds": list(TRAIN), "events": len(train), "base_rates": base,
                     "families": list(POOLS), "explore": 0.35, "regularisation": 1.0}

    evals = {"TRAIN (in-sample, explore)": train,
             "LIVE Groq LLM buyers (gpt-oss-120b, recorded)": live_events(),
             "DEV, deployed seller": collect(DEV, 0.0, "DEV"),
             "DEV, exploring seller": collect(DEV, 0.35, "DEV explore"),
             "HOLDOUT 101-105, deployed seller": collect(HOLDOUT, 0.0, "HOLDOUT")}
    md = ["# Opponent intelligence: calibration report", "",
          "Generated by `python research/v523/train_oi.py`. Logistic weights fitted on TRAIN seeds 3000-3006, isotonic "
          "calibration map fitted on TRAIN seeds 3007-3009 (both TRAIN only; "
          f"{len(train):,} labelled offer events, all six buyer families, 35% price exploration). Every other row is "
          "out of sample: seeds the fit never saw. FINAL seeds 9001-9005 are not read here.", "",
          "*Deployed seller* = the seller exactly as it negotiates (no exploration), i.e. the states where the model's "
          "probabilities are actually used. Base-rate Brier = the score of always predicting the TRAIN base rate; "
          "skill = 1 - Brier/base-rate Brier (above 0 means the model adds information).", ""]
    png = []
    for target, label in (("acc", "P(buyer accepts our offer at its next turn)"), ("exit", "P(buyer walks away at its next turn)")):
        md += [f"## {label}", "", "Features: " + ", ".join(f"`{k}`" for k in model[target]["keys"]), "",
               "| data | events | observed rate | mean predicted | Brier | base-rate Brier | skill | log loss | AUC | accuracy @0.5 |",
               "|---|---|---|---|---|---|---|---|---|---|"]
        for name, rows in evals.items():
            pa, pe = predict(model, rows)
            p = pa if target == "acc" else pe
            y = [r["_" + target] for r in rows]
            m = metrics(p, y, base[target])
            md.append(f"| {name} | {m['n']:,} | {m['rate']:.3f} | {m['mean_p']:.3f} | {m['brier']:.4f} | {m['brier_ref']:.4f} | "
                      f"{m['skill']:+.3f} | {m['logloss']:.4f} | {m['auc']:.3f} | {m['acc@0.5']:.3f} |")
            if name.startswith("DEV, deployed") or name.startswith("HOLDOUT"):
                png.append((target, name, bins(p, y)))
        rows = evals["HOLDOUT 101-105, deployed seller"]
        pa, pe = predict(model, rows)
        p = pa if target == "acc" else pe
        md += ["", "Reliability on HOLDOUT (deployed seller):", "", "| predicted bin | events | mean predicted | observed |", "|---|---|---|---|"]
        for lo, hi, n, mp, ob in bins(p, [r["_" + target] for r in rows]):
            md.append(f"| {lo:.1f}-{hi:.1f} | {n:,} | {mp:.3f} | {ob:.3f} |")
        md += ["", "Drift check, per buyer family on HOLDOUT (mean predicted vs observed; a large gap means the population "
               "pattern learned in TRAIN does not carry over to that family):", "",
               "| family | events | mean predicted | observed | Brier |", "|---|---|---|---|---|"]
        for fam in POOLS:
            sub = [(a, r["_" + target]) for a, r in zip(p, rows) if r["_family"] == fam]
            if sub:
                md.append(f"| {fam} | {len(sub):,} | {statistics.mean(a for a, _ in sub):.3f} | "
                          f"{statistics.mean(b for _, b in sub):.3f} | {statistics.mean((a - b) ** 2 for a, b in sub):.4f} |")
        md.append("")
    md += ["## Coefficients (embedded in `research/opponent_model.py`, `OI_MODEL`)", "", "```json", json.dumps(
        {k: {kk: (([round(x, 4) for x in vv]) if kk == "w" else vv) for kk, vv in v.items()} for k, v in model.items() if k != "meta"},
        indent=1), "```", "",
        "Limitations: these are rule-based and LLM-like bot populations. The probabilities describe them, not the hidden "
        "LLM buyers; the decisions that use them (see `reports/internal/ablation_holdout.txt`) were adopted only where they also "
        "held up on seeds and families not used for fitting.", ""]
    Path("reports/oi_calibration.md").write_text("\n".join(md), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6))
    for ax, target, title in ((axes[0], "acc", "Accept next turn"), (axes[1], "exit", "Walk away next turn")):
        ax.plot([0, 1], [0, 1], color="#999", lw=1, ls="--", label="perfect calibration")
        for (t, name, bb), col in zip([x for x in png if x[0] == target], ("#1f6feb", "#d1242f")):
            ax.plot([b[3] for b in bb], [b[4] for b in bb], marker="o", color=col, label=name)
        ax.set_title(title)
        ax.set_xlabel("predicted probability")
        ax.set_ylabel("observed frequency")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.legend(fontsize=8, loc="upper left")
    fig.suptitle("OpponentIntelligence reliability (out of sample)")
    fig.tight_layout()
    fig.savefig("reports/oi_reliability.png", dpi=110)

    target = Path(__file__).resolve().parents[1] / "opponent_model.py"
    src = target.read_text(encoding="utf-8")
    emb = {k: v for k, v in model.items() if k != "meta"}
    emb["acc"]["w"] = [round(x, 6) for x in emb["acc"]["w"]]
    emb["exit"]["w"] = [round(x, 6) for x in emb["exit"]["w"]]
    block = "# --- OI_MODEL BEGIN (generated; do not hand-edit) ---\nOI_MODEL = " + json.dumps(emb, sort_keys=True) + \
            "\n# --- OI_MODEL END ---"
    src = re.sub(r"# --- OI_MODEL BEGIN.*?# --- OI_MODEL END ---", lambda _: block, src, flags=re.S)
    target.write_text(src, encoding="utf-8")
    Path("reports/oi_model.json").write_text(json.dumps(model, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
