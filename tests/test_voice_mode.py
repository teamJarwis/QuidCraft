"""Voice mode (app/static/jarvis.js): wired into the page, served by the desk, and a full spoken conversation in a real
browser when Playwright and Chrome are installed (skipped otherwise). Speech output is stubbed so sentences end at once;
the lines a person would say are typed into the overlay, which goes through the same path as recognised speech."""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
_os.chdir(_ROOT)
import re, shutil, socket, subprocess, tempfile, time, unittest, urllib.request

ROOT = _ROOT
STUB = """window.__said=[];const _S=window.speechSynthesis;_S.speak=function(u){window.__said.push(u.text);
setTimeout(()=>{u.onstart&&u.onstart();setTimeout(()=>{u.onend&&u.onend();},20);},5);};_S.cancel=function(){};
delete window.SpeechRecognition;delete window.webkitSpeechRecognition;"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Wiring(unittest.TestCase):
    def test_page_loads_voice_mode_after_the_desk(self):
        html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
        self.assertIn("/static/jarvis.css", html)
        self.assertLess(html.index("/static/desk.js"), html.index("/static/jarvis.js"))

    def test_files_are_plain_served_names(self):
        for f in ("jarvis.js", "jarvis.css"):
            self.assertTrue((ROOT / "app" / "static" / f).is_file())
            self.assertRegex(f, r"^[a-z0-9_-]+\.(css|js)$")      # the only names the static route serves

    def test_no_price_logic_in_voice_mode(self):
        js = (ROOT / "app" / "static" / "jarvis.js").read_text(encoding="utf-8")
        self.assertIn('send(text, {})', js)                        # every shop sentence goes through the desk's /api/chat
        self.assertIsNone(re.search(r"(?:fetch|post)\(\s*[\"']/api/chat", js))   # never calls the engine on its own
        self.assertNotIn("unit_price", js)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_script_parses(self):
        subprocess.run(["node", "--check", str(ROOT / "app" / "static" / "jarvis.js")], check=True)


SLOW = """window.__said=[];window.__cancels=0;let __cur=null,__t=0;const _S=window.speechSynthesis;
_S.speak=function(u){window.__said.push(u.text);__cur=u;setTimeout(()=>{u.onstart&&u.onstart();},5);
 __t=setTimeout(()=>{if(__cur===u){__cur=null;u.onend&&u.onend();}},1500);};
_S.cancel=function(){window.__cancels++;clearTimeout(__t);const u=__cur;__cur=null;if(u&&u.onerror)u.onerror({});};
window.__srs=[];class FakeSR{constructor(){this.continuous=false;this.interimResults=false;window.__srs.push(this);}
 start(){setTimeout(()=>this.onstart&&this.onstart(),0)} stop(){this._end()} abort(){this._end()}
 _end(){if(this.ended)return;this.ended=true;setTimeout(()=>this.onend&&this.onend(),0)}
 emit(t,fin){this.onresult&&this.onresult({resultIndex:0,results:[Object.assign([{transcript:t}],{isFinal:!!fin})]});}}
window.SpeechRecognition=FakeSR;window.webkitSpeechRecognition=FakeSR;
navigator.mediaDevices&&(navigator.mediaDevices.getUserMedia=()=>Promise.reject(new Error('no mic in test')));"""


class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("playwright not installed")
        cls.port = free_port()
        env = dict(_os.environ, PORT=str(cls.port), DESK_DATA_DIR=tempfile.mkdtemp(prefix="qc-voice-"))
        cls.srv = subprocess.Popen([_sys.executable, "app/server.py"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/api/health", timeout=1)
                break
            except Exception:
                time.sleep(0.2)
        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as e:
            cls.pw.stop(); cls.srv.terminate()
            raise unittest.SkipTest(f"no browser: {e}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.terminate(); cls.srv.wait(5)

    def page(self, stub=STUB):
        # one shared browser context, so the page's files come from its cache as in a real browser; thirteen fresh
        # contexts in a minute would re-download every file and trip the desk's own per-address rate limit
        if not hasattr(type(self), "ctx"):
            type(self).ctx = self.browser.new_context(viewport={"width": 1280, "height": 820})
        pg = self.ctx.new_page()
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.add_init_script(stub)
        pg.goto(f"http://127.0.0.1:{self.port}/?skip#negotiate")
        pg.wait_for_timeout(2000)
        pg.click("#jvLaunch", force=True)
        pg.wait_for_timeout(600)
        return pg

    def say(self, pg, text, wait=1500):
        n = pg.evaluate("window.__said.length")
        pg.fill(".jv-type input", text)
        pg.press(".jv-type input", "Enter")
        pg.wait_for_timeout(wait)
        return " ".join(pg.evaluate("window.__said")[n:])

    def test_shop_conversation_by_voice(self):
        pg = self.page()
        self.assertIn("I'm QuidCraft", " ".join(pg.evaluate("window.__said")))
        self.assertIn("First, ", self.say(pg, "I want 2 caps"))             # options are read out
        self.assertIn("2 x Pacevo Baseball Cap", self.say(pg, "the white one"))
        heard = self.say(pg, "1800 for both")
        self.assertRegex(heard, r"\d rupees")
        self.assertNotRegex(heard, r"\d, rupees")                            # "2,024 rupees", never "2,024, rupees"
        self.assertIn("Deal confirmed: 2 times Pacevo", self.say(pg, "deal"))
        self.say(pg, "goodbye")
        self.assertFalse(pg.evaluate("QuidVoice.state().open"))
        self.assertEqual(self.errors, [])
        pg.close()

    def test_cofounder_briefs_proposes_and_acts_on_yes(self):
        pg = self.page()
        pg.click(".jv-mode button[data-m=cofounder]")
        pg.wait_for_timeout(1500)
        brief = " ".join(pg.evaluate("window.__said"))
        self.assertIn("out of stock", brief)
        self.assertIn("Should I open the inventory page", brief)
        self.assertIn("Done. Inventory is open.", self.say(pg, "yes, do it"))
        self.assertEqual(pg.evaluate("location.hash"), "#inventory")
        self.assertRegex(self.say(pg, "how many Pacevo caps are left?"), r"Pacevo Baseball Cap, White: \d+ in stock")
        self.assertEqual(self.errors, [])
        pg.close()

    EAR = "window.__srs.filter(r=>r.continuous&&!r.ended).slice(-1)[0]"

    def test_talking_over_the_ai_stops_it_and_answers(self):
        pg = self.page(SLOW)
        pg.wait_for_timeout(300)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "speak")
        self.assertTrue(pg.evaluate(f"!!({self.EAR})"), "an ear is open while it speaks")
        pg.evaluate(f"{self.EAR}.emit('Hi I am QuidCraft the seller for this store', false)")    # its own echo
        pg.wait_for_timeout(100)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "speak")
        self.assertEqual(pg.evaluate("window.__cancels"), 1)          # only the cancel before the greeting
        n = pg.evaluate("window.__said.length")
        pg.evaluate(f"{self.EAR}.emit('wait I want 2 caps', true)")
        pg.wait_for_timeout(150)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "listen")   # cut off mid-sentence
        self.assertGreaterEqual(pg.evaluate("window.__cancels"), 2)
        pg.wait_for_timeout(2600)                                     # the pause ends the turn, the store answers
        self.assertIn("products match", " ".join(pg.evaluate("window.__said")[n:]))     # answering "I want 2 caps"
        self.assertEqual(pg.evaluate("desk.chat.filter(m=>m.role!=='seller').map(m=>m.text)"), ["I want 2 caps"])
        self.assertEqual(self.errors, [])
        pg.close()

    def test_a_cue_word_alone_stops_and_listens_without_sending(self):
        pg = self.page(SLOW)
        pg.wait_for_timeout(300)
        pg.evaluate(f"{self.EAR}.emit('stop', true)")
        pg.wait_for_timeout(1700)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "listen")
        self.assertIsNone(pg.evaluate("typeof desk!=='undefined'&&desk?desk.chat.length:null"))   # nothing sent
        pg.close()

    def test_misheard_echo_of_its_own_voice_does_not_interrupt(self):
        pg = self.page(SLOW)
        pg.wait_for_timeout(300)
        # laptop speakers: the mic hears the greeting back, garbled ("QuidCraft" as "quick craft", numbers as words)
        pg.evaluate(f"{self.EAR}.emit('hi I am quick craft the seller for this store tell me what you would like', false)")
        pg.wait_for_timeout(150)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "speak")
        self.assertEqual(pg.evaluate("window.__cancels"), 1)
        pg.close()

    def test_real_interruption_without_a_cue_word_still_works(self):
        pg = self.page(SLOW)
        pg.wait_for_timeout(300)
        pg.evaluate(f"{self.EAR}.emit('actually show me some watches please', false)")
        pg.wait_for_timeout(150)
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "listen")
        pg.close()

    def test_interrupt_by_voice_switch_off_means_no_ear_while_speaking(self):
        pg = self.page(SLOW)
        pg.click(".jv-barge")
        pg.wait_for_timeout(100)
        self.assertEqual(pg.evaluate("localStorage.getItem('qcBarge')"), "off")
        self.assertFalse(pg.evaluate(f"!!({self.EAR})"), "no ear while it speaks")
        pg.evaluate("localStorage.removeItem('qcBarge')")
        pg.close()

    def test_echo_heard_right_after_it_stops_speaking_is_ignored(self):
        pg = self.page(SLOW)
        pg.wait_for_timeout(4200)                                     # greeting done, normal listening is open
        ear = "window.__srs.filter(r=>!r.continuous&&!r.ended).slice(-1)[0]"
        self.assertTrue(pg.evaluate(f"!!({ear})"))
        pg.evaluate(f"{ear}.emit('work out a price with you', true)")  # the tail of its own last sentence
        pg.evaluate(f"{ear}.stop()")
        pg.wait_for_timeout(400)
        self.assertIsNone(pg.evaluate("typeof desk!=='undefined'&&desk?desk.chat.length:null"))   # nothing sent
        self.assertEqual(pg.evaluate("QuidVoice.state().state"), "listen")                      # still listening
        pg.close()

    def test_background_is_inert_while_open_and_restored_after(self):
        pg = self.page()
        self.assertTrue(pg.evaluate("document.querySelector('header.top').inert"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(400)
        self.assertFalse(pg.evaluate("document.querySelector('header.top').inert"))
        pg.close()


if __name__ == "__main__":
    unittest.main()
