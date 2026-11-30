"""Upgrade 3: the multi-model arena, exercised end to end with a MOCK model transport (no network). Proves that the
pipeline runs, that families are grouped by lineage, and that mock runs are never counted as live results."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "research/v523", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import json, os, shutil, sys, tempfile, unittest
import llm_agents as A
import model_arena as MA


def fake_https(provider, model, system, messages, max_tokens, timeout):
    n = len(messages)
    return json.dumps({"action": "counter", "price": 900 * (n + 2), "text": "Could you do a little better?"}), 300, 40


class Arena(unittest.TestCase):
    def test_families_are_lineages_not_endpoints(self):
        self.assertEqual(MA.family("openai/gpt-oss-120b"), MA.family("openai/gpt-oss-20b"))
        self.assertEqual(MA.family("qwen/qwen3.8-27b"), "Alibaba Qwen")
        self.assertEqual(MA.family("llama-3.3-70b-versatile"), "Meta Llama")
        self.assertNotEqual(MA.family("qwen/qwen3.8-27b"), MA.family("openai/gpt-oss-120b"))

    def test_mock_run_is_listed_but_never_counted(self):
        import run_llm_eval as R
        real = A._https
        A._https = fake_https
        self.addCleanup(setattr, A, "_https", real)
        self.assertFalse(A.transport_is_live())
        for k in ("GROQ_API_KEY", "LLM_PROVIDER"):
            self.addCleanup(os.environ.pop, k, None)
        os.environ.update(GROQ_API_KEY="offline-test", LLM_PROVIDER="groq")
        with tempfile.TemporaryDirectory() as d:
            run = os.path.join(d, "live_mock_qwen")
            sys.argv = ["run_llm_eval.py", "--engine-only", "--skip-check", "--n", "1", "--workers", "1",
                        "--buyer-provider", "groq", "--buyer-model", "qwen/qwen3.8-27b", "--out", run]
            R.main()
            self.assertEqual(json.load(open(os.path.join(run, "results.json")))["transport"], "mock")
            self.assertIn("OFFLINE REHEARSAL", open(os.path.join(run, "report.md")).read())
            import live_runs
            shutil.copytree(live_runs.find("live_groq_run2"), os.path.join(d, "live_groq_run2"))
            fams = MA.main(d)
            self.assertNotIn("Alibaba Qwen", fams)
            self.assertIn("OpenAI gpt-oss", fams)
            md = open(os.path.join(d, "model_arena.md")).read()
            self.assertIn("MOCK transport", md)
            self.assertIn("Alibaba Qwen | **PENDING**", md)

    def test_real_transport_is_live(self):
        self.assertTrue(A.transport_is_live())


if __name__ == "__main__":
    unittest.main()
