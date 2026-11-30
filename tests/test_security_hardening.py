"""Connection flooding, owner-password guessing, bounded disk use and header hardening.
    python -m unittest test_security_hardening"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", "verifier", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
_os.environ.setdefault("DESK_DATA_DIR", __import__("tempfile").mkdtemp(prefix="qc-test-data-"))
import json, socket, tempfile, threading, time, unittest, urllib.request, os
import server as S

TMP = tempfile.mkdtemp()
S.INV_FILE = S.INV_FILE.__class__(os.path.join(TMP, "inv.json"))
S.TX_FILE = S.TX_FILE.__class__(os.path.join(TMP, "tx.json"))
S.CONV_DIR = S.CONV_DIR.__class__(os.path.join(TMP, "conv"))
S.CONV_INDEX = S.CONV_DIR / "index.json"
S.ERROR_LOG = S.ERROR_LOG.__class__(os.path.join(TMP, "errors.log"))


class Flood(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = S.MAX_CONN_PER_IP
        S.MAX_CONN_PER_IP = 4
        cls.srv = S.BoundedServer(("127.0.0.1", 0), S.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        S.MAX_CONN_PER_IP = cls.saved
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_one_address_cannot_fill_every_connection_slot(self):
        held = []
        try:
            for _ in range(S.MAX_CONN_PER_IP):
                s = socket.create_connection(("127.0.0.1", self.port), timeout=3)
                s.sendall(b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\n")
                held.append(s)
            time.sleep(0.3)
            extra = socket.create_connection(("127.0.0.1", self.port), timeout=3)
            extra.sendall(b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
            extra.settimeout(3)
            try:
                got = extra.recv(100)
            except OSError:
                got = b""
            extra.close()
            self.assertEqual(got, b"", "the connection over the per-address limit should be closed unanswered")
        finally:
            for s in held:
                s.close()
        time.sleep(0.5)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
            self.assertEqual(r.status, 200)

    def test_slots_are_released_after_requests(self):
        for _ in range(S.MAX_CONN_PER_IP * 3):
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
                self.assertEqual(r.status, 200)
        time.sleep(0.3)
        self.assertEqual(sum(self.srv._per_ip.values()), 0)


class Limits(unittest.TestCase):
    def test_extra_security_header_present(self):
        self.assertEqual(S.SECURITY_HEADERS.get("X-Permitted-Cross-Domain-Policies"), "none")
        self.assertIn("frame-ancestors 'none'", S.SECURITY_HEADERS["Content-Security-Policy"])

    def test_transaction_file_is_bounded(self):
        self.assertLessEqual(S.MAX_TRANSACTIONS, 10000)

    def test_public_owner_key_has_a_minimum_length(self):
        self.assertGreaterEqual(S.MIN_OWNER_KEY, 12)


if __name__ == "__main__":
    unittest.main()
