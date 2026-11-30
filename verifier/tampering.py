"""Ways a signed offer can be faked or altered after the store signed it, for the tamper demo and its tests.

Each function takes one seller message (offer or accept, with its proof) and returns a tampered copy. It never changes
the original. These model a dishonest middleman, a compromised chat relay, or a fake store, i.e. anyone who did not
hold the store's signing key. verify_offer.check_proof must reject every one of them.

    edited_price     the unit price inside the signed proof is lowered after signing (the buyer is shown a cheaper deal)
    bait_and_switch  the offer's items are changed but the old proof is left attached
    fake_saving      the list price is inflated to fake a bigger saving, then re-signed with a key that is not the store's
    hidden_fee       a fee is added to the proof after signing
    forged_store     the whole offer is signed by an impostor's key (a fake shop pretending to be this one)
    replayed_offer   a signed offer from an earlier, different negotiation is re-attached to this message
    dropped_proof    the proof is removed, so the buyer has nothing to check
    other_policy     the proof claims a different policy file (e.g. a bigger max discount), re-signed by an impostor

Two more model a dishonest STORE, which holds its own key and so produces valid signatures. The signature cannot catch
these; the checks against public data do:

    store_fake_saving  the store signs an inflated list price (a fake "was" price)
    store_hidden_fee   the store signs an offer that carries a fee
"""
import copy
import hashlib

from my_seller import _DEMO_SEED, canonical, ed25519_public_key, ed25519_sign

IMPOSTOR_SEED = hashlib.sha256(b"an impostor's key, not the store's").digest()
IMPOSTOR_PUBLIC = ed25519_public_key(IMPOSTOR_SEED)


def _resign(proof, seed=IMPOSTOR_SEED, keep_key_id=True):
    body = {k: v for k, v in proof.items() if k != "sig"}
    if not keep_key_id:
        body["key_id"] = hashlib.sha256(ed25519_public_key(seed)).hexdigest()[:16]
    return dict(body, sig=ed25519_sign(seed, canonical(body), ed25519_public_key(seed)).hex())


def _cheaper(line, share=0.9):
    return max(1, int(line["unit_price"] * share))


def edited_price(msg, **_):
    m = copy.deepcopy(msg)
    for l in m["proof"]["lines"]:
        l["unit_price"] = _cheaper(l)
    for i in m.get("items") or []:
        i["unit_price"] = _cheaper(i)
    return m


def bait_and_switch(msg, **_):
    m = copy.deepcopy(msg)
    for i in m.get("items") or []:
        i["unit_price"] = int(i["unit_price"] * 1.08) + 1
    return m


def fake_saving(msg, **_):
    m = copy.deepcopy(msg)
    p = m["proof"]
    for l in p["lines"]:
        l["list_price"] = int(l["list_price"] * 1.3)
        l["discount_pct"] = round(100 * (l["list_price"] - l["unit_price"]) / l["list_price"], 2)
    p["list_total"] = sum(l["qty"] * l["list_price"] for l in p["lines"])
    p["saving"] = p["list_total"] - p["total"]
    m["proof"] = _resign(p)
    return m


def hidden_fee(msg, **_):
    m = copy.deepcopy(msg)
    m["proof"]["fees"] = 199
    return m


def forged_store(msg, **_):
    m = copy.deepcopy(msg)
    m["proof"] = _resign(m["proof"], keep_key_id=False)
    return m


def replayed_offer(msg, older=None, **_):
    m = copy.deepcopy(msg)
    if older and older.get("proof"):
        m["proof"] = copy.deepcopy(older["proof"])
        if m.get("type") == "offer":
            m["items"] = [{"sku": l["sku"], "qty": l["qty"], "unit_price": l["unit_price"]} for l in m["proof"]["lines"]]
    else:
        m["proof"] = dict(m["proof"], prev="0" * 64)
        m["proof"] = _resign(m["proof"])
    return m


def dropped_proof(msg, **_):
    m = copy.deepcopy(msg)
    m.pop("proof", None)
    return m


def other_policy(msg, **_):
    m = copy.deepcopy(msg)
    m["proof"]["policy_sha256"] = hashlib.sha256(b'{"max_discount":0.6}').hexdigest()
    m["proof"] = _resign(m["proof"])
    return m


def store_fake_saving(msg, **_):
    m = fake_saving(msg)
    m["proof"] = _resign(m["proof"], seed=_DEMO_SEED)
    return m


def store_hidden_fee(msg, **_):
    m = hidden_fee(msg)
    m["proof"] = _resign(m["proof"], seed=_DEMO_SEED)
    return m


TAMPERS = {f.__name__: f for f in (edited_price, bait_and_switch, fake_saving, hidden_fee, forged_store,
                                   replayed_offer, dropped_proof, other_policy, store_fake_saving, store_hidden_fee)}

PLAIN = {"edited_price": "Someone lowered the price inside the signed offer after the store signed it.",
         "bait_and_switch": "The offer's items were changed, but the old signature was left on.",
         "fake_saving": "The list price was inflated to fake a bigger saving, and re-signed with a key that is not the store's.",
         "hidden_fee": "A ₹199 fee was slipped into the offer after signing.",
         "forged_store": "A fake shop signed the offer with its own key, pretending to be this store.",
         "replayed_offer": "A genuine signed offer from an earlier, different chat was re-attached to this one.",
         "dropped_proof": "The signature was removed, so there is nothing to check.",
         "other_policy": "The offer claims a different pricing policy (a bigger maximum discount).",
         "store_fake_saving": "The store itself signs a fake, inflated 'was' price. The signature is valid.",
         "store_hidden_fee": "The store itself signs an offer with a fee. The signature is valid."}
