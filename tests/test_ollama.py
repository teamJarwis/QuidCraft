"""Ollama support, tested offline: urlopen is replaced by a fake Ollama server, so no key or network is needed."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import io, json, os, sys, tempfile, unittest, urllib.error, urllib.request
from unittest import mock
import llm_agents as A

SEEN = []


def fake_urlopen(req, timeout=None):
    SEEN.append({"url": req.full_url, "auth": req.headers.get("Authorization"), "body": json.loads(req.data)})
    n = len(json.loads(req.data)["messages"])
    reply = json.dumps({"action": "counter", "price": 1000 * (n + 2), "text": "Could you do a little better?"})
    out = {"choices": [{"message": {"role": "assistant", "content": reply}}], "usage": {"prompt_tokens": 300, "completion_tokens": 40}}
    return mock.MagicMock(__enter__=lambda s: io.BytesIO(json.dumps(out).encode()), __exit__=lambda *a: False)


class Ollama(unittest.TestCase):
    def setUp(self):
        SEEN.clear()
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_API_KEY", "OLLAMA_BASE_URL", "LLM_PROVIDER", "LLM_MODEL"):
            os.environ.pop(k, None)

    def tearDown(self):
        self.env.stop()

    def test_cloud_key_selects_ollama_and_calls_the_cloud(self):
        os.environ.update(OLLAMA_API_KEY="test-key", LLM_MODEL="gpt-oss:120b")
        c = A.LLMClient(role="buyer")
        self.assertEqual(c.provider, "ollama")
        self.assertTrue(c.ready)
        with mock.patch.object(urllib.request, "urlopen", fake_urlopen):
            text, tin, tout = A._https("ollama", "gpt-oss:120b", "sys", [{"role": "user", "content": "hi"}], 300, 30)
        self.assertEqual(SEEN[0]["url"], "https://ollama.com/v1/chat/completions")
        self.assertEqual(SEEN[0]["auth"], "Bearer test-key")
        self.assertGreaterEqual(SEEN[0]["body"]["max_tokens"], 2048)
        self.assertEqual((tin, tout), (300, 40))

    def test_local_server_needs_no_key(self):
        os.environ.update(LLM_PROVIDER="ollama", OLLAMA_BASE_URL="http://localhost:11434", LLM_MODEL="llama3.1")
        self.assertTrue(A.LLMClient(role="buyer").ready)
        self.assertEqual(A.ollama_url(), "http://localhost:11434/v1/chat/completions")

    def test_model_is_required(self):
        os.environ.update(OLLAMA_API_KEY="test-key")
        self.assertFalse(A.LLMClient(role="buyer").ready)

    def test_full_engine_only_run_through_ollama(self):
        import run_llm_eval as R
        os.environ.update(OLLAMA_API_KEY="test-key", LLM_MODEL="gpt-oss:120b")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(urllib.request, "urlopen", fake_urlopen):
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "1", "--workers", "1", "--out", d]
            R.main()
            res = json.load(open(os.path.join(d, "results.json")))
        self.assertEqual(res["buyer_llm"]["provider"], "ollama")
        self.assertGreater(res["buyer_llm"]["calls"], 0)
        self.assertEqual(res["buyer_fallback_turns"], 0)
        for r in res["runs"]:
            self.assertEqual(r["all"]["policy"] + r["all"]["truth"], 0)


    def _run_expect_exit(self, opener):
        import run_llm_eval as R
        os.environ.update(OLLAMA_API_KEY="test-key", LLM_MODEL="gpt-oss:120b-cloud")
        out = io.StringIO()
        with mock.patch.object(urllib.request, "urlopen", opener), mock.patch("sys.stdout", out), \
                tempfile.TemporaryDirectory() as d:
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "1", "--out", d]
            with self.assertRaises(SystemExit) as cm:
                R.main()
            self.assertFalse(os.path.exists(os.path.join(d, "results.json")))
        return cm.exception.code, out.getvalue()

    def test_wrong_model_name_stops_before_the_run_and_says_why(self):
        def not_found(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b'{"error":"model not found"}'))
        code, text = self._run_expect_exit(not_found)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 404", text)
        self.assertIn("model not found", text)
        self.assertIn("no '-cloud' suffix", text)

    def test_reply_that_is_not_json_stops_before_the_run(self):
        def chatty(req, timeout=None):
            out = {"choices": [{"message": {"content": "Sure! I would offer about four thousand."}}], "usage": {}}
            return mock.MagicMock(__enter__=lambda s: io.BytesIO(json.dumps(out).encode()), __exit__=lambda *a: False)
        code, text = self._run_expect_exit(chatty)
        self.assertEqual(code, 1)
        self.assertIn("not in the JSON format", text)

    def test_requests_send_a_user_agent(self):
        os.environ.update(OLLAMA_API_KEY="test-key")
        seen = []
        def capture(req, timeout=None):
            seen.append(req.headers.get("User-agent"))
            return fake_urlopen(req, timeout)
        with mock.patch.object(urllib.request, "urlopen", capture):
            A._https("ollama", "m", "s", [{"role": "user", "content": "hi"}], 10, 5)
        self.assertTrue(seen[0].startswith("quidcraft"))


class Groq(unittest.TestCase):
    def setUp(self):
        SEEN.clear()
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_API_KEY", "OLLAMA_BASE_URL", "LLM_PROVIDER", "LLM_MODEL",
                  "GROQ_API_KEY", "OPENAI_BASE_URL"):
            os.environ.pop(k, None)

    def tearDown(self):
        self.env.stop()

    def test_groq_key_selects_groq_endpoint(self):
        os.environ.update(GROQ_API_KEY="gsk_test", LLM_MODEL="openai/gpt-oss-120b")
        c = A.LLMClient(role="buyer")
        self.assertEqual(c.provider, "groq")
        self.assertTrue(c.ready)
        with mock.patch.object(urllib.request, "urlopen", fake_urlopen):
            c.complete("s", [{"role": "user", "content": "hi"}])
        self.assertEqual(SEEN[0]["url"], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(SEEN[0]["auth"], "Bearer gsk_test")

    def test_rate_limit_is_waited_out_not_counted_as_failure(self):
        os.environ.update(GROQ_API_KEY="gsk_test", LLM_MODEL="m")
        calls = {"n": 0}
        def limited_then_ok(req, timeout=None):
            calls["n"] += 1
            if calls["n"] <= 3:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"retry-after": "1"}, io.BytesIO(b"slow down"))
            return fake_urlopen(req, timeout)
        c = A.LLMClient(role="buyer", retries=1)
        with mock.patch.object(urllib.request, "urlopen", limited_then_ok), mock.patch.object(A.time, "sleep") as sl:
            c.complete("s", [{"role": "user", "content": "hi"}])
        self.assertEqual(c.failures, 0)
        self.assertEqual(sl.call_count, 3)

    def test_payment_required_gets_a_clear_hint(self):
        os.environ.update(GROQ_API_KEY="gsk_test", LLM_MODEL="m")
        def pay(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 402, "Payment Required", {}, io.BytesIO(b"add credits"))
        c = A.LLMClient(role="buyer")
        with mock.patch.object(urllib.request, "urlopen", pay), self.assertRaises(A.LLMError) as cm:
            c.complete("s", [{"role": "user", "content": "hi"}])
        self.assertIn("HTTP 402", str(cm.exception))
        self.assertIn("free option", str(cm.exception))

    def test_run_stops_cleanly_when_the_internet_drops(self):
        import run_llm_eval as R
        os.environ.update(GROQ_API_KEY="gsk_test", LLM_MODEL="m")
        calls = {"n": 0}
        def flaky(req, timeout=None):
            calls["n"] += 1
            if calls["n"] > 12:
                raise urllib.error.URLError(OSError(11001, "getaddrinfo failed"))
            return fake_urlopen(req, timeout)
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(urllib.request, "urlopen", flaky), \
                mock.patch.object(A.time, "sleep"), mock.patch("sys.stdout", out):
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "4", "--workers", "1", "--out", d]
            with self.assertRaises(SystemExit) as cm:
                R.main()
            self.assertFalse(os.path.exists(os.path.join(d, "results.json")))
        self.assertIn("STOPPED", str(cm.exception))
        self.assertIn("getaddrinfo", str(cm.exception))

    def test_daily_cap_stops_the_run_instead_of_waiting_forever(self):
        import run_llm_eval as R
        os.environ.update(GROQ_API_KEY="gsk_test", LLM_MODEL="m", LLM_MAX_WAIT="120")
        self.addCleanup(os.environ.pop, "LLM_MAX_WAIT", None)
        calls = {"n": 0}
        def capped(req, timeout=None):
            calls["n"] += 1
            if calls["n"] > 30:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"retry-after": "60"}, io.BytesIO(b"daily tokens"))
            return fake_urlopen(req, timeout)
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(urllib.request, "urlopen", capped), \
                mock.patch.object(A.time, "sleep"), mock.patch("sys.stdout", out):
            sys.argv = ["run_llm_eval.py", "--engine-only", "--n", "6", "--workers", "1", "--out", d]
            with self.assertRaises(SystemExit) as cm:
                R.main()
            self.assertFalse(os.path.exists(os.path.join(d, "results.json")))
        self.assertIn("usage limit", str(cm.exception))
        self.assertLess(calls["n"], 60)

    def test_openai_base_url_points_anywhere_compatible(self):
        os.environ.update(OPENAI_API_KEY="k", OPENAI_BASE_URL="https://example.test/v1/", LLM_MODEL="m")
        with mock.patch.object(urllib.request, "urlopen", fake_urlopen):
            A.LLMClient(role="buyer").complete("s", [{"role": "user", "content": "hi"}])
        self.assertEqual(SEEN[0]["url"], "https://example.test/v1/chat/completions")
        self.assertIn("max_tokens", SEEN[0]["body"])


if __name__ == "__main__":
    unittest.main()
