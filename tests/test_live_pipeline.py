"""Offline rehearsal of run_llm_eval.py: the HTTPS layer is replaced by a scripted fake model so the whole pipeline (five personas,
both sellers, metering, report, transcripts, replay) can be exercised without a key. The numbers it prints are NOT results.
    python -m unittest test_live_pipeline -v"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, os, random, sys, tempfile, unittest
import llm_agents as A

def fake_https(provider, model, system, messages, max_tokens, timeout):
    if "SELLER agent" in system:
        return json.dumps({"intent": "bargainer", "strategy": "hold", "message": "Thanks for your patience, here is my best price.", "reason": "fake"}), 400, 60
    n = len(messages)
    return json.dumps({"action": "counter", "price": 1000 * (n + 2), "text": "Could you do a little better?"}), 300, 40

class T(unittest.TestCase):
    def test_pipeline(self):
        import run_llm_eval as R
        real = A._https
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real)
        self.addCleanup(os.environ.pop, "ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "LLM_PROVIDER", None)
        os.environ.update(ANTHROPIC_API_KEY="offline-test", LLM_PROVIDER="anthropic")
        with tempfile.TemporaryDirectory() as d:
            sys.argv = ["run_llm_eval.py", "--n", "2", "--workers", "2", "--out", d, "--price-in", "3", "--price-out", "15", "--with-engine"]
            R.main()
            res = json.load(open(os.path.join(d, "results.json")))
            self.assertEqual(len(res["runs"]), 3)
            for r in res["runs"]:
                self.assertEqual(r["all"]["policy"] + r["all"]["truth"], 0)
            self.assertGreater(res["seller_llm"]["calls"], 0); self.assertGreater(res["buyer_llm"]["calls"], 0)
            self.assertIsNotNone(res["cost_per_negotiation_usd"])
            lines = [json.loads(l) for l in open(os.path.join(d, "transcripts.jsonl"))]
            self.assertTrue(any(l["audit"] for l in lines))
            self.assertIn("Latency and cost", open(os.path.join(d, "report.md")).read())

    def test_engine_only(self):
        import run_llm_eval as R
        real = A._https
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real)
        self.addCleanup(os.environ.pop, "ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "LLM_PROVIDER", None)
        os.environ.update(ANTHROPIC_API_KEY="offline-test", LLM_PROVIDER="anthropic")
        with tempfile.TemporaryDirectory() as d:
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "2", "--workers", "2", "--out", d, "--price-in", "3", "--price-out", "15"]
            R.main()
            res = json.load(open(os.path.join(d, "results.json")))
            self.assertTrue(res["engine_only"])
            self.assertEqual([r["label"] for r in res["runs"]], ["engine (submitted my_seller.py)", "baseline"])
            self.assertEqual(res["seller_llm"]["calls"], 0)
            self.assertIsNotNone(res["runs"][0]["seller_ms_p95"])
            for r in res["runs"]:
                self.assertEqual(r["all"]["policy"] + r["all"]["truth"], 0)

    def test_run_names_the_seller_it_played(self):
        """A run records the SHA-256 of the my_seller.py that played; the arena calls it current only if that matches
        today's file, and never counts a mock run however current it is."""
        import hashlib, run_llm_eval as R
        sys.path.insert(0, str(_ROOT / "research" / "v523"))
        import model_arena as MA
        real = A._https
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real)
        self.addCleanup(os.environ.pop, "ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "LLM_PROVIDER", None)
        os.environ.update(ANTHROPIC_API_KEY="offline-test", LLM_PROVIDER="anthropic")
        with tempfile.TemporaryDirectory() as d:
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "1", "--workers", "1", "--out", d]
            R.main()
            res = json.load(open(os.path.join(d, "results.json")))
            today = hashlib.sha256((_ROOT / "my_seller.py").read_bytes()).hexdigest()
            self.assertEqual(res["seller_sha256"], today)
            meta = MA.run_meta(_Path(d))
            self.assertEqual(MA.seller_version([], meta["seller_sha"]), "current (this my_seller.py)")
            self.assertTrue(MA.seller_version([], "0" * 64).startswith("earlier build"))
            self.assertEqual(meta["transport"], "mock")

    def test_resume_after_network_loss(self):
        """A dropped connection during the baseline keeps the finished engine run; the same command then runs only the baseline."""
        import run_llm_eval as R
        real, real_run = A._https, R.run_one
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real); self.addCleanup(setattr, R, "run_one", real_run)
        self.addCleanup(os.environ.pop, "ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "LLM_PROVIDER", None)
        os.environ.update(ANTHROPIC_API_KEY="offline-test", LLM_PROVIDER="anthropic")
        calls = []
        def flaky(label, *x, **k):
            calls.append(label)
            if label == "baseline":
                raise R.NetworkLost("simulated drop")
            return real_run(label, *x, **k)
        with tempfile.TemporaryDirectory() as d:
            argv = ["run_llm_eval.py", "--engine-only", "--n", "1", "--workers", "1", "--out", d, "--skip-check"]
            R.run_one = flaky; sys.argv = list(argv)
            with self.assertRaises(SystemExit) as cm:
                R.main()
            self.assertIn("Saved and kept: engine", str(cm.exception))
            self.assertFalse(os.path.exists(os.path.join(d, "report.md")))
            first = json.load(open(R.partial_path(d, "engine (submitted my_seller.py)")))
            R.run_one = lambda label, *x, **k: (calls.append(label), real_run(label, *x, **k))[1]; sys.argv = list(argv)
            R.main()
            self.assertEqual(calls, ["engine (submitted my_seller.py)", "baseline", "baseline"])
            res = json.load(open(os.path.join(d, "results.json")))
            self.assertEqual(res["runs"][0]["all"], first["all"])
            self.assertGreaterEqual(res["buyer_llm"]["calls"], first["buyer_counts"]["calls"])
            self.assertFalse(os.path.exists(R.partial_path(d, "engine (submitted my_seller.py)")))

    def test_only_baseline(self):
        import run_llm_eval as R
        real = A._https
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real)
        self.addCleanup(os.environ.pop, "ANTHROPIC_API_KEY", None); self.addCleanup(os.environ.pop, "LLM_PROVIDER", None)
        os.environ.update(ANTHROPIC_API_KEY="offline-test", LLM_PROVIDER="anthropic")
        with tempfile.TemporaryDirectory() as d:
            sys.argv = ["run_llm_eval.py", "--engine-only", "--only", "baseline", "--n", "1", "--workers", "1", "--out", d, "--skip-check"]
            R.main()
            self.assertTrue(os.path.exists(R.partial_path(d, "baseline")))
            self.assertFalse(os.path.exists(os.path.join(d, "report.md")))

if __name__ == "__main__": unittest.main()
