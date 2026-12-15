"""Live desk: a buyer who asks for fewer units mid-negotiation ("just one wallet for 900") is priced on that quantity."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import os, tempfile, unittest
import server as S

S.record = lambda *a, **k: None
S.INV_FILE = S.INV_FILE.__class__(os.path.join(tempfile.mkdtemp(), "inv.json"))


def chat(sid, text):
    return S.desk_message({"session": sid, "text": text, "view": "owner"})


def offer_qty(sid):
    return {i["sku"]: i["qty"] for i in S.SESSIONS[sid]["last_offer"]}


class FewerUnits(unittest.TestCase):
    def setUp(self):
        S.SESSIONS.clear()

    def test_just_one_shrinks_a_two_unit_basket(self):
        chat("q1", "I want 2 Tanaro Zip Wallet Brown for 1500 total")
        self.assertEqual(offer_qty("q1"), {"S008": 2})
        chat("q1", "skip the second one, just one wallet for 900")
        self.assertEqual(offer_qty("q1"), {"S008": 1})

    def test_a_plain_price_keeps_the_quantity(self):
        chat("q2", "I want 2 Tanaro Zip Wallet Brown for 1500 total")
        chat("q2", "1 more try: 1700")
        self.assertEqual(offer_qty("q2"), {"S008": 2})

    def test_raises_the_quantity_when_asked(self):
        # Changed on purpose: the jury test "I want 3 instead" used to end in a 2-unit deal. A quantity the buyer
        # asks for (within stock) is now the quantity priced, up or down (tests/test_desk_followups.py).
        chat("q3", "I want 2 Tanaro Zip Wallet Brown for 1500 total")
        chat("q3", "make it 5 wallets for 1800")
        self.assertEqual(offer_qty("q3"), {"S008": 5})


if __name__ == "__main__":
    unittest.main()
