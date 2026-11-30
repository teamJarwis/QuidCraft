"""The desk on a public address: without the owner password no cost-derived number leaves the server, and reset is
refused. Also the public-key endpoint and the tamper test.   python -m unittest test_hosting"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import json, os, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
import server as S

S.record = lambda *a, **k: None
TMP = tempfile.mkdtemp()
S.INV_FILE = S.INV_FILE.__class__(os.path.join(TMP, "inv.json"))
S.TX_FILE = S.TX_FILE.__class__(os.path.join(TMP, "tx.json"))


def contains_secret(x):
    if isinstance(x, dict):
        return any(k in S.SECRET_FIELDS or contains_secret(v) for k, v in x.items())
    if isinstance(x, list):
        return any(contains_secret(v) for v in x)
    return False


class Hosted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = S.OWNER_KEY
        S.OWNER_KEY = "owner-pass"
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()
        S.OWNER_KEY = cls.saved

    def call(self, path, body=None, key=None):
        h = {"Content-Type": "application/json", **({"X-Owner-Key": key} if key else {})}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", None if body is None else json.dumps(body).encode(), h)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_visitor_never_sees_costs(self):
        for text in ("I want 1 Wavlo Digital Sport Watch", "I can pay 3800", "too much, 3900?"):
            code, r = self.call("/api/chat", {"session": "pub1", "view": "owner", "text": text})
            self.assertEqual(code, 200)
            self.assertEqual(r["view"], "buyer")
            self.assertFalse(contains_secret(r), text)
        self.assertFalse(contains_secret(self.call("/api/state")[1]))
        self.assertFalse(contains_secret(self.call("/api/simulate", {"buyer": "cooperative", "seed": 1})[1]))

    def test_owner_with_password_sees_everything(self):
        code, st = self.call("/api/state", key="owner-pass")
        self.assertIn("cost", st["inventory"][0])
        self.assertTrue(self.call("/api/health", key="owner-pass")[1]["owner"])
        self.assertFalse(self.call("/api/health", key="wrong")[1]["owner"])

    def test_reset_needs_the_password(self):
        self.assertEqual(self.call("/api/reset", {})[0], 403)
        self.assertEqual(self.call("/api/reset", {}, key="wrong")[0], 403)
        self.assertEqual(self.call("/api/reset", {}, key="owner-pass")[0], 200)

    def test_public_key_and_tamper(self):
        k = self.call("/api/public-key")[1]
        self.assertEqual(len(k["public_key"]), 64)
        self.call("/api/chat", {"session": "pub2", "text": "I want 1 Wavlo Digital Sport Watch"})
        code, r = self.call("/api/chat", {"session": "pub2", "text": "I can pay 3800"})
        self.assertTrue(r["proof"]["verified"])
        import tampering as T
        for kind in T.TAMPERS:
            t = self.call("/api/tamper", {"session": "pub2", "kind": kind})[1]
            self.assertFalse(t["verified"], kind)
            self.assertTrue(t["fails"], kind)
        self.assertIn("error", self.call("/api/tamper", {"session": "nobody", "kind": "edited_price"})[1])


if __name__ == "__main__":
    unittest.main()
