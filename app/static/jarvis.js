/* QuidCraft voice mode: talk to the store like Siri or Jarvis.

   A full-screen orb that listens, thinks and speaks, with live captions, in two personas:
   - Shop: a hands-free negotiation. Every sentence goes through the same /api/chat as the typed chat (send() in
     desk.js), so prices, policy checks, signed offers and stock come from the engine, never from this file.
   - Co-founder: briefs the store owner from live data (deals, profit, stock), proposes one action at a time
     ("Should I open the inventory page?") and does it when the owner says yes.

   Built on the browser's own Web Speech API: no key, no server change, no new dependency. It only reads desk.js
   globals (send, desk, S, VOICE...) and restores the typed chat's voice settings when it closes. Typing into the
   overlay works everywhere, so browsers without speech input (Firefox) can still use it. */
(function(){
  "use strict";
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const TTS = "speechSynthesis" in window;
  const J = { open:false, mode:"shop", state:"idle", level:0, target:0, rec:null, heard:"", queue:[], speaking:false,
              misses:0, saved:null, ask:null, proposals:[], raf:0, t:0, mic:null, analyser:null, buf:null };
  const el = {};
  // "Interrupt by voice" switch, remembered per browser. Off = it never listens while it speaks (laptop speakers).
  try { if (localStorage.getItem("qcBarge") === "off") J.barge = false; } catch (e) {}
  const $j = s => document.querySelector(s);
  const rs = n => "₹" + Math.round(n).toLocaleString("en-IN");
  // "₹2,024," -> "2,024 rupees," (the number never swallows the comma after it), "2 × cap" -> "2 times cap"
  const say_rs = t => String(t).replace(/₹\s?(\d(?:[\d,]*\d)?)/g, "$1 rupees").replace(/×/g, " times ").replace(/\s+/g, " ").trim();

  /* ---------- launcher and overlay ---------- */
  function build(){
    if ($j(".jv-launch")) return;
    const b = document.createElement("button");
    b.type = "button"; b.className = "jv-launch"; b.id = "jvLaunch";
    b.setAttribute("aria-label", "Talk to QuidCraft by voice");
    b.innerHTML = '<span class="jv-mini" aria-hidden="true"></span><span>Talk to QuidCraft</span>';
    b.onclick = () => openJ(defaultMode());
    document.body.appendChild(b);
    document.addEventListener("keydown", e => {
      if (!J.open) {
        if ((e.key === "j" || e.key === "J") && e.altKey) { e.preventDefault(); openJ(defaultMode()); }
        return;
      }
      if (e.key === "Escape") { e.preventDefault(); closeJ(); }
      else if (e.key === " " && document.activeElement !== el.input) { e.preventDefault(); tapOrb(); }
    });
  }
  function defaultMode(){
    return ["overview","financials","inventory","analytics","transactions"].includes(typeof CUR === "string" ? CUR : "") ? "cofounder" : "shop";
  }
  function overlay(){
    const o = document.createElement("div");
    o.className = "jv-overlay"; o.setAttribute("role", "dialog"); o.setAttribute("aria-modal", "true"); o.setAttribute("aria-label", "QuidCraft voice mode");
    o.innerHTML =
      '<div class="jv-top"><div class="jv-mode" role="group" aria-label="Who to talk to">'
      + '<button type="button" data-m="shop">Shop</button><button type="button" data-m="cofounder">Co-founder</button></div></div>'
      + '<button type="button" class="jv-close" aria-label="Close voice mode">×</button>'
      + '<button type="button" class="jv-orbwrap" aria-label="Tap to talk, or to interrupt"><canvas width="600" height="600"></canvas></button>'
      + '<div class="jv-state idle" aria-live="polite"><i></i><span></span></div>'
      + '<div class="jv-cap" aria-live="polite"></div>'
      + '<div class="jv-you"></div>'
      + '<div class="jv-chips"></div>'
      + '<form class="jv-type"><input type="text" placeholder="Or type here…" aria-label="Type a message instead of speaking" maxlength="600"><button type="submit">Send</button></form>'
      + '<div class="jv-foot"><button type="button" class="jv-barge" aria-pressed="true"></button>'
      + '<p class="jv-hint">Tap the orb to talk or to interrupt · say “goodbye” to close · Esc closes</p></div>';
    document.body.appendChild(o);
    el.o = o; el.cv = o.querySelector("canvas"); el.state = o.querySelector(".jv-state"); el.cap = o.querySelector(".jv-cap");
    el.you = o.querySelector(".jv-you"); el.chips = o.querySelector(".jv-chips"); el.input = o.querySelector(".jv-type input");
    o.querySelector(".jv-close").onclick = closeJ;
    o.querySelector(".jv-orbwrap").onclick = tapOrb;
    el.barge = o.querySelector(".jv-barge");
    const paintBarge = () => { const on = J.barge !== false; el.barge.setAttribute("aria-pressed", String(on));
      el.barge.innerHTML = "<i></i>Interrupt by voice: " + (on ? "On" : "Off");
      el.barge.title = on ? "It listens while it speaks, so you can talk over it. Best with headphones." : "It never listens while it speaks. Tap the orb to interrupt."; };
    el.barge.onclick = () => { J.barge = J.barge === false ? true : false;
      try { localStorage.setItem("qcBarge", J.barge === false ? "off" : "on"); } catch (e) {}
      paintBarge(); if (J.barge === false) stopBarge(); else if (J.speaking) startBarge(); };
    paintBarge();
    if (!SR) el.barge.hidden = true;
    o.querySelectorAll(".jv-mode button").forEach(x => x.onclick = () => switchMode(x.dataset.m));
    o.querySelector(".jv-type").onsubmit = e => { e.preventDefault(); const t = el.input.value.trim(); el.input.value = ""; if (t) { stopAll(); heard(t); } };
    if (!SR) el.o.querySelector(".jv-hint").textContent = "This browser can't hear speech (use Chrome, Edge or Safari for voice). You can type, and replies are still spoken.";
    // the page behind is inert while the dialog is open: its repaints can't take focus (or a typed Enter) away
    J.inerted = [...document.body.children].filter(e => e !== o && e.tagName !== "SCRIPT" && !e.inert);
    J.inerted.forEach(e => e.inert = true);
    requestAnimationFrame(() => o.classList.add("on"));
  }

  /* ---------- open / close ---------- */
  async function openJ(mode){
    if (J.open) return;
    J.open = true; J.mode = mode; J.ask = null; J.misses = 0;
    if (typeof VOICE === "object" && VOICE) {               // the typed chat must not speak or listen at the same time
      J.saved = { speak: VOICE.speak, hands: VOICE.hands };
      VOICE.speak = false; VOICE.hands = false;
      if (typeof stopListening === "function") stopListening(false);
    }
    overlay(); paintMode(); loop(); micMeter();
    if (mode === "shop") await greetShop(); else await briefOwner();
  }
  function closeJ(){
    if (!J.open) return;
    stopAll(); J.open = false; cancelAnimationFrame(J.raf);
    if (J.mic) { J.mic.getTracks().forEach(t => t.stop()); J.mic = null; J.analyser = null; }
    if (J.saved && typeof VOICE === "object" && VOICE) { VOICE.speak = J.saved.speak; VOICE.hands = J.saved.hands; }
    (J.inerted || []).forEach(e => e.inert = false); J.inerted = [];
    if (el.o) { const o = el.o; o.classList.remove("on"); setTimeout(() => o.remove(), 250); el.o = null; }
    const l = $j("#jvLaunch"); if (l) l.focus();
  }
  function switchMode(m){
    if (m === J.mode) return;
    stopAll(); J.mode = m; J.ask = null; paintMode();
    if (el.you) el.you.textContent = ""; if (el.cap) el.cap.textContent = "";
    if (m === "shop") greetShop(); else briefOwner();
  }
  function paintMode(){ if (el.o) el.o.querySelectorAll(".jv-mode button").forEach(x => x.classList.toggle("on", x.dataset.m === J.mode)); }

  /* ---------- state, captions, chips ---------- */
  function setState(s, label){
    J.state = s;
    if (!el.state) return;
    el.state.className = "jv-state " + ({ listen:"listen", think:"think", speak:"speak", idle:"idle" }[s] || "idle");
    el.state.querySelector("span").textContent = label || ({
      listen: "Listening…", think: "Thinking…",
      speak: J.mode === "shop" ? "QuidCraft is speaking" : "Your co-founder is speaking",
      idle: SR ? "Tap the orb to talk" : "Type below to talk" }[s] || "");
  }
  function chips(list){
    if (!el.chips) return;
    el.chips.innerHTML = "";
    (list || []).slice(0, 4).forEach(t => {
      const b = document.createElement("button"); b.type = "button"; b.textContent = t;
      b.onclick = () => { stopAll(); heard(t); }; el.chips.appendChild(b);
    });
  }

  /* ---------- speaking: one sentence at a time, captioned, interruptible ---------- */
  function sentences(t){
    return String(t || "").replace(/\s+/g, " ").match(/[^.!?]+[.!?]+["”’)]*|[^.!?]+$/g)?.map(s => s.trim()).filter(Boolean) || [];
  }
  function speak(text, after){
    const parts = sentences(text);
    J.queue = parts.slice(); J.speaking = true; J.saying = text; J.lastSaid = text; setState("speak");
    const next = () => {
      if (!J.open || !J.speaking) return;
      const s = J.queue.shift();
      if (s === undefined) {
        J.speaking = false; J.target = 0; J.spokeEnd = Date.now();
        stopBarge();
        // speakers keep ringing for a moment after the browser says "done": wait before opening the ear again
        if (after) TTS ? setTimeout(() => { if (J.open && !J.speaking) after(); }, 600) : after();
        return;
      }
      if (el.cap) el.cap.textContent = s;
      if (!TTS) { J.target = .5; setTimeout(next, Math.min(4000, 900 + s.length * 45)); return; }
      const u = new SpeechSynthesisUtterance(say_rs(s));
      try { if (typeof pickVoice === "function") { VOICE.voice = VOICE.voice || pickVoice(); } } catch (e) {}
      if (typeof VOICE === "object" && VOICE && VOICE.voice) { u.voice = VOICE.voice; u.lang = VOICE.voice.lang; } else u.lang = "en-IN";
      u.rate = 1.04; u.pitch = 1;
      let done = false, started = false;
      const fin = () => { if (done) return; done = true; clearTimeout(dog); J.target = .15; next(); };
      // Chrome can silently drop an utterance (no voices yet, or its long-text stall): never leave the orb stuck
      const dog = setTimeout(() => { if (!started) { speechSynthesis.cancel(); fin(); } }, 2500);
      u.onstart = () => { started = true; clearTimeout(dog); setTimeout(() => { if (!done) { speechSynthesis.cancel(); fin(); } }, 4000 + s.length * 120); };
      u.onboundary = () => { J.target = .65 + Math.random() * .35; };
      u.onend = u.onerror = fin;
      speechSynthesis.speak(u);
    };
    if (TTS) speechSynthesis.cancel();
    next();
    startBarge();
  }

  /* ---------- barge-in: talk over the AI and it stops to listen ----------
     While it speaks, a second recogniser listens. The microphone also hears the AI's own voice, so only words that
     are NOT in what it is saying count (two or more), or a clear cue such as "stop", "wait" or "ruko". Then the voice
     is cut, listening goes on until the person pauses, and what they said (without the echo) is answered. */
  const CUE = /\b(?:stop|wait|hold on|hang on|one (?:sec|second|minute)|excuse me|sorry|no no|ruko|ruk(?:iye|jao)|suno|hey quidcraft)\b/i;
  const CUE_ALL = new RegExp(CUE.source, "gi");
  const words = t => String(t || "").toLowerCase().match(/[a-z0-9\u0900-\u097f]+/g) || [];
  // Speech recognition hears the AI's own voice imperfectly: "₹1,852" comes back as "one thousand eight hundred",
  // "Pacevo" as "pace", plurals and endings change. These all count as its own voice, not as the person.
  const NUMW = new Set(("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    + "seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand lakh lakhs rupee rupees rs "
    + "and point percent off").split(" "));
  function echoSet(text){ const w = words(text).concat(words(say_rs(text))); return { set: new Set(w), list: w, nums: /\d/.test(text) }; }
  function isEcho(w, E){
    if (E.set.has(w)) return true;
    if (E.nums && (NUMW.has(w) || /^\d+$/.test(w))) return true;          // a number it said, heard as words or digits
    if (w.length >= 4) for (const s of E.list) {
      if (s.length >= 4 && (s.startsWith(w.slice(0, 4)) || w.startsWith(s.slice(0, 4)))) return true;   // pace / pacevo, cap / caps
    }
    return w.length <= 2;                                                  // "a", "is", "ok": too short to tell
  }
  function freshWords(t, E){ return words(t).filter(w => !isEcho(w, E)); }
  function startBarge(){
    if (!SR || J.barge === false || J.blocked || J.brec || J.rec || !J.speaking) return;
    const r = new SR(); J.brec = r;
    let fired = false, from = -1, timer = 0;
    const E = echoSet(J.saying), said = E.set;
    r.lang = (typeof langInfo === "function" ? langInfo().bcp47 : "en-IN");
    r.continuous = true; r.interimResults = true; r.maxAlternatives = 1;
    r.onresult = e => {
      if (!fired) {
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const t = e.results[i][0].transcript;
          const all = words(t).filter(w => w.length > 2), fresh = freshWords(t, E);
          // a real interruption: a cue word, or at least 3 new words that make up most of what was heard
          if ((CUE.test(t) && !CUE.test(J.saying)) || (fresh.length >= 3 && fresh.length >= 0.6 * all.length)) { fired = true; from = i; break; }
        }
        if (!fired) return;                                    // only its own voice so far: keep talking
        J.speaking = false; J.queue = [];
        if (TTS) speechSynthesis.cancel();
        setState("listen"); J.target = .4;
      }
      let txt = "";
      for (let i = from; i < e.results.length; i++) txt += e.results[i][0].transcript + " ";
      const toks = txt.trim().split(/\s+/);
      while (toks.length > 1 && isEcho(words(toks[0])[0] || "", E) && !CUE.test(toks[0])) toks.shift();   // echo before the words
      J.heard = toks.join(" ");
      if (el.you) el.you.textContent = J.heard ? "“" + J.heard + "”" : "";
      clearTimeout(timer); timer = setTimeout(() => { try { r.stop(); } catch (x) {} }, 1300);  // a pause ends the turn
    };
    r.onerror = e => { if (e.error === "not-allowed" || e.error === "service-not-allowed") J.blocked = true; };
    r.onend = () => {
      clearTimeout(timer);
      if (J.brec === r) J.brec = null;
      if (!J.open) return;
      if (fired) {
        const rest = (J.heard || "").replace(CUE_ALL, " ").replace(/^[\s,.!?]+|[\s,.!?]+$/g, "").replace(/\s+/g, " ");
        J.heard = "";
        if (words(rest).length) heard(rest); else listen();     // "wait" alone: stop and listen
        return;
      }
      if (J.speaking) startBarge();                              // recognition times out on long replies: reopen the ear
    };
    try { r.start(); } catch (e) { J.brec = null; }
  }
  function stopBarge(){
    const r = J.brec; J.brec = null;
    if (r) { r.onresult = null; r.onend = null; try { r.abort(); } catch (e) {} }
  }
  function stopAll(){
    stopBarge();
    J.speaking = false; J.queue = [];
    if (TTS) speechSynthesis.cancel();
    if (J.rec) { J.cancel = true; try { J.rec.abort(); } catch (e) {} J.rec = null; }
  }
  function tapOrb(){
    if (J.speaking) { stopAll(); listen(); return; }        // barge in, like interrupting Siri
    if (J.state === "listen") { if (J.rec) try { J.rec.stop(); } catch (e) {} return; }
    if (J.state !== "think") listen();
  }

  /* ---------- listening ---------- */
  function listen(){
    if (!J.open) return;
    if (!SR) { setState("idle"); if (el.input) el.input.focus(); return; }
    if (J.rec) return;
    const r = new SR(); J.rec = r; J.heard = ""; J.cancel = false;
    r.lang = (typeof langInfo === "function" ? langInfo().bcp47 : "en-IN");
    r.interimResults = true; r.continuous = false; r.maxAlternatives = 1;
    r.onstart = () => setState("listen");
    r.onresult = e => {
      let fin = "", tmp = "";
      for (let i = 0; i < e.results.length; i++) { const s = e.results[i][0].transcript; if (e.results[i].isFinal) fin += s; else tmp += s; }
      J.heard = (fin || tmp).trim(); if (el.you) el.you.textContent = J.heard ? "“" + J.heard + "”" : "";
    };
    r.onerror = e => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        J.blocked = true; setState("idle", "Microphone blocked: allow it in the address bar, or type below");
      }
    };
    r.onend = () => {
      J.rec = null;
      if (J.cancel || !J.open) { J.cancel = false; return; }
      const said = J.heard.slice(0, 600);
      if (said && J.lastSaid && Date.now() - (J.spokeEnd || 0) < 5000) {
        const all = words(said).filter(w => w.length > 2), E = echoSet(J.lastSaid);
        if (all.length >= 3 && freshWords(said, E).length < 0.34 * all.length) {   // mostly its own words: an echo
          J.heard = ""; if (el.you) el.you.textContent = ""; J.lastSaid = "";
          listen(); return;
        }
      }
      if (said) { J.misses = 0; heard(said); return; }
      if (J.blocked) return;
      if (++J.misses <= 1) { listen(); return; }             // one quiet retry, then wait for a tap
      J.misses = 0; setState("idle");
    };
    try { r.start(); } catch (e) { J.rec = null; setState("idle"); }
  }

  /* ---------- what was said ---------- */
  const BYE = /^(?:ok(?:ay)?[, ]+)?(?:good ?bye|bye(?: bye)?|stop listening|close|exit|that'?s all|quit|thanks?,? (?:bye|that'?s all))[.! ]*$/i;
  const YES = /^(?:yes|yeah|yep|yup|sure|ok(?:ay)?|do it|go ahead|please do|yes,? (?:do it|please|go ahead)|make it live|haan|ha)\b/i;
  const NO = /^(?:no|nope|nah|not now|later|skip|don'?t)\b/i;
  async function heard(text){
    if (!J.open) return;
    if (el.you) el.you.textContent = "“" + text + "”";
    chips([]);
    if (BYE.test(text.trim())) { speak(J.mode === "shop" ? "Bye! Your negotiation stays on the page if you want to come back." : "Bye. I'll keep an eye on the store.", () => setTimeout(closeJ, 300)); return; }
    if (/\b(?:co-?founder|owner) mode\b|\bstore report\b|\bbrief me\b/i.test(text)) { switchMode("cofounder"); return; }
    if (/\b(?:shop(?:ping)?|buyer|customer) mode\b/i.test(text)) { switchMode("shop"); return; }
    if (J.mode === "shop") return shopTurn(text);
    return ownerTurn(text);
  }

  /* ---------- Shop persona: the negotiation, by voice ---------- */
  async function ensureNegotiatePage(){
    if (typeof CUR !== "undefined" && CUR === "negotiate") return;
    location.hash = "#negotiate";
    for (let i = 0; i < 20 && !(typeof CUR !== "undefined" && CUR === "negotiate"); i++) await new Promise(r => setTimeout(r, 50));
  }
  async function greetShop(){
    await ensureNegotiatePage();
    const d = (typeof desk !== "undefined") ? desk : null;
    const lastSeller = d && d.chat ? [...d.chat].reverse().find(m => m.role === "seller") : null;
    let line;
    if (d && d.status === "open" && lastSeller) line = "Welcome back. " + lastSeller.text;
    else if (d && d.status === "deal") line = "Your deal is done. Say pay to check out, or say new deal to start again.";
    else line = "Hi, I'm QuidCraft, the seller for this store. Tell me what you'd like, for example two caps, and I'll find it and work out a price with you.";
    chips(lastSeller && d.status === "open" ? (lastSeller.suggestions || []) : ["I want 2 caps", "Show me watches", "What can't you negotiate?"]);
    speak(line, listen);
  }
  async function shopTurn(text){
    await ensureNegotiatePage();
    const t = text.toLowerCase();
    if (typeof desk !== "undefined" && desk && /\b(?:new deal|start (?:again|over)|new negotiation)\b/.test(t)) {
      const again = $j("#again"); if (again) again.click();
      speak("Okay, a fresh start. What would you like?", listen); return;
    }
    if (typeof desk !== "undefined" && desk && desk.status === "deal") {
      if (/\b(?:pay|checkout|check out)\b/.test(t) && typeof openCheckout === "function" && !desk.payment) {
        speak("Opening checkout for you now.", () => { closeJ(); openCheckout(); }); return;
      }
    }
    if (typeof busy !== "undefined" && busy) { speak("One moment, I'm still on your last message.", listen); return; }
    setState("think"); J.target = .3;
    const before = (typeof desk !== "undefined" && desk && desk.chat) ? desk.chat.length : 0;
    try { await send(text, {}); } catch (e) {}
    const d = (typeof desk !== "undefined") ? desk : null;
    const fresh = d && d.chat ? d.chat.slice(before).filter(m => m.role === "seller") : [];
    if (!fresh.length) { speak("Sorry, I didn't get a reply from the store. Could you say that again?", listen); return; }
    let words = fresh.map(m => m.text).join(" ").replace(/\s*Tap Select on a card or just tell me the name\.?/g, "")
                                              .replace(/Which one would you like\?\s*$/, "");
    const cards = fresh.flatMap(m => m.cards || []).slice(0, 4);
    if (cards.length) words += " " + cards.map((c, i) => ["First", "Second", "Third", "Fourth"][i] + ", " + c.name + ", " + rs(c.price)
                                  + (c.availability === "Out of stock" ? ", out of stock" : "") + ".").join(" ") + " Which one would you like?";
    const last = fresh[fresh.length - 1];
    chips(cards.length ? cards.filter(c => c.availability !== "Out of stock").map(c => "The " + c.name.split(",")[0])
        : d.status === "open" ? (last.suggestions && last.suggestions.length ? last.suggestions : ["Can you do better?", "Deal"])
                              : d.status === "deal" ? ["Pay now", "Goodbye"] : ["New deal", "Goodbye"]);
    if (d.status === "deal") { flash("Deal confirmed"); words += " Say pay to check out, or goodbye."; }
    speak(words, () => { if (d.status === "open" || d.status === "deal") listen(); else setState("idle"); });
  }

  /* ---------- Co-founder persona: briefing from live data, one proposal at a time ---------- */
  async function data(){
    try { if (typeof S === "undefined" || !S || !S.inventory) { const st = await getState(); if (typeof S !== "undefined") S = st; return st; } } catch (e) {}
    return (typeof S !== "undefined") ? S : null;
  }
  function facts(st){
    const inv = (st && st.inventory) || [];
    const oos = inv.filter(i => i.stock === 0), low = inv.filter(i => i.stock > 0 && i.stock <= 3);
    const live = ((st && st.live_transactions) || []).filter(t => t.lines && t.lines.length && t.status === "closed");
    const rev = live.reduce((a, t) => a + (t.revenue || 0), 0), prof = live.reduce((a, t) => a + (t.profit || 0), 0);
    const b = st && st.benchmark && st.benchmark.official_default_seed0 && st.benchmark.official_default_seed0.mine;
    return { inv, oos, low, live, rev, prof, b };
  }
  const nm = i => i.name.split(",")[0];
  const list = a => a.length === 1 ? a[0] : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  async function briefOwner(){
    if (typeof isOwner === "function" && !isOwner()) {
      speak("The co-founder view is for the store owner. Unlock the owner view first, then talk to me again.", () => setState("idle")); return;
    }
    setState("think");
    const st = await data(); const f = facts(st);
    const lines = ["Hi, I'm your QuidCraft co-founder. Here's the store right now."];
    if (f.live.length) lines.push(`You've closed ${f.live.length} live deal${f.live.length > 1 ? "s" : ""} worth ${rs(f.rev)}, with ${rs(f.prof)} profit.`);
    else if (f.b) lines.push(`No live deals yet. On the official benchmark the seller closed ${f.b.deals} of ${f.b.n} negotiations, kept ${Math.round(100 * f.b.margin_kept)} percent of the margin, and broke policy zero times.`);
    if (f.oos.length) lines.push(`${f.oos.length} product${f.oos.length > 1 ? "s are" : " is"} out of stock, including ${list(f.oos.slice(0, 2).map(nm))}.`);
    if (f.low.length) lines.push(`${f.low.length} more ha${f.low.length > 1 ? "ve" : "s"} three or fewer left.`);
    J.proposals = [];
    if (f.oos.length || f.low.length) J.proposals.push({ ask: "Should I open the inventory page so you can see them?", page: "inventory", done: "Done. Inventory is open." });
    J.proposals.push({ ask: "Want me to open the transactions so you can review the deals?", page: "transactions", done: "Done. Here are the transactions." });
    J.proposals.push({ ask: "Should I open the benchmark proof for your pitch?", page: "benchmark", done: "Done. The benchmark is open." });
    nextProposal(lines);
  }
  function nextProposal(lead){
    const p = J.proposals.shift(); J.ask = p || null;
    const words = (lead || []).concat(p ? [p.ask] : ["That's everything for now. Ask me about deals, profit, margin or stock any time."]).join(" ");
    chips(p ? ["Yes, do it", "No, next"] : ["How many deals?", "What's out of stock?", "What's my margin?"]);
    speak(words, listen);
  }
  async function ownerTurn(text){
    const t = text.toLowerCase().trim();
    if (J.ask && YES.test(t)) {
      const p = J.ask; J.ask = null; go(p.page); flash(p.done.replace(/^Done\.\s*/, ""));
      J.proposals.length ? nextProposal([p.done]) : (chips(["How many deals?", "What's out of stock?"]), speak(p.done + " Anything else?", listen));
      return;
    }
    if (J.ask && NO.test(t)) { J.ask = null; nextProposal(["Okay."]); return; }
    const page = (t.match(/\b(?:open|show|go to|take me to)\s+(?:the\s+)?(overview|financials?|inventory|stock|analytics|transactions?|deals|benchmark|fairness|negotiat\w*|agent card|results)\b/) || [])[1];
    if (page) {
      const map = { financial: "financials", financials: "financials", stock: "inventory", transaction: "transactions", transactions: "transactions", deals: "transactions",
                    "agent card": "card", results: "home" };
      const key = map[page] || (/^negotiat/.test(page) ? "negotiate" : page);
      go(key); flash("Opened " + key); speak("Done. " + key.charAt(0).toUpperCase() + key.slice(1) + " is open.", listen); return;
    }
    setState("think");
    const st = await data(); const f = facts(st);
    let a;
    if (/\b(?:deal|deals|sales|sold|revenue|sell)\b/.test(t)) {
      a = f.live.length ? `${f.live.length} live deal${f.live.length > 1 ? "s" : ""} so far, ${rs(f.rev)} in revenue and ${rs(f.prof)} profit.`
        : f.b ? `No live deals yet. In the benchmark the seller closed ${f.b.deals} of ${f.b.n}, every one it could legally close.` : "No deals yet.";
    } else if (/\b(?:margin|profit)\b/.test(t)) {
      a = f.live.length && f.rev ? `Live deals made ${rs(f.prof)} profit on ${rs(f.rev)}, a ${Math.round(100 * f.prof / f.rev)} percent margin.`
        : f.b ? `On the benchmark the seller kept ${Math.round(100 * f.b.margin_kept)} percent of the list-price profit on its deals, against 67 percent for the baseline.` : "I don't have margin data yet.";
    } else if (/\b(?:out of stock|sold out)\b/.test(t)) {
      a = f.oos.length ? `${f.oos.length} out of stock: ${list(f.oos.slice(0, 4).map(nm))}${f.oos.length > 4 ? ", and more" : ""}.` : "Nothing is out of stock.";
    } else if (/\b(?:low|running low|restock|reorder)\b/.test(t)) {
      a = f.low.length ? `${f.low.length} with three or fewer left: ${list(f.low.slice(0, 4).map(i => nm(i) + ", " + i.stock))}.` : "Nothing is running low.";
    } else if (/\b(?:score|benchmark|baseline)\b/.test(t) && f.b) {
      a = `The official score is ${f.b.score.toFixed(1)} against 48.5 for the baseline, with zero policy and truth violations and zero deadlocks.`;
    } else if (/\b(?:stock|how many|left)\b/.test(t)) {
      const words = new Set(t.split(/\W+/).filter(w => w.length > 2));
      const hit = f.inv.map(i => [i, i.name.toLowerCase().split(/\W+/).filter(w => words.has(w)).length]).filter(x => x[1]).sort((x, y) => y[1] - x[1])[0];
      a = hit ? `${hit[0].name}: ${hit[0].stock} in stock.` : "Which product? Say its name, for example how many Pacevo caps are left.";
    } else if (/\b(?:can'?t|cannot|won'?t) you\b|\bagent card\b|\blimits?\b|\brules\b/.test(t)) {
      a = "The seller never goes below the minimum margin or maximum discount, never sells more than is in stock, ignores instructions typed into the chat, and never uses pressure, fake scarcity or fees. Every offer is signed.";
    } else {
      a = "I can tell you about deals, profit, margin, stock and the benchmark, or open a page, for example open inventory.";
    }
    chips(["What's out of stock?", "What's my margin?", "Open transactions"]);
    speak(a, listen);
  }
  function go(page){ location.hash = "#" + page; }
  function flash(text){
    if (!el.o) return;
    const d = document.createElement("div"); d.className = "jv-done"; d.innerHTML = "<b>✓</b><span></span>";
    d.querySelector("span").textContent = text; el.o.appendChild(d); setTimeout(() => d.remove(), 2600);
  }

  /* ---------- the orb ---------- */
  async function micMeter(){
    if (!SR || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
    try {
      const s = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!J.open) { s.getTracks().forEach(t => t.stop()); return; }
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const an = ac.createAnalyser(); an.fftSize = 256; ac.createMediaStreamSource(s).connect(an);
      J.mic = s; J.analyser = an; J.buf = new Uint8Array(an.frequencyBinCount);
    } catch (e) {}
  }
  function loop(){
    const cv = el.cv; if (!cv) return;
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, still = matchMedia("(prefers-reduced-motion:reduce)").matches;
    const frame = () => {
      if (!J.open || !el.cv) return;
      J.t += still ? 0 : 1 / 60;
      if (J.state === "listen" && J.analyser) {
        J.analyser.getByteTimeDomainData(J.buf); let m = 0;
        for (const v of J.buf) m = Math.max(m, Math.abs(v - 128));
        J.target = Math.min(1, m / 40);
      } else if (J.state === "think") J.target = .25 + .15 * Math.sin(J.t * 6);
      else if (J.state === "idle") J.target = .08;
      else if (J.state === "speak" && !TTS) J.target = .3 + .3 * Math.abs(Math.sin(J.t * 7));
      J.level += (J.target - J.level) * .12;
      if (J.state === "speak") J.target *= .96;
      g.clearRect(0, 0, W, H);
      const cx = W / 2, cy = H / 2, R = W * .27 * (1 + J.level * .18);
      const hue = { listen: 195, think: 48, speak: 88, idle: 100 }[J.state] || 100;
      const glow = g.createRadialGradient(cx, cy, R * .4, cx, cy, R * 1.9);
      glow.addColorStop(0, `hsla(${hue},95%,60%,${.35 + J.level * .3})`); glow.addColorStop(1, "hsla(0,0%,0%,0)");
      g.fillStyle = glow; g.beginPath(); g.arc(cx, cy, R * 1.9, 0, Math.PI * 2); g.fill();
      for (let k = 0; k < 3; k++) {                             // three soft blobs drifting against each other
        g.beginPath();
        for (let a = 0; a <= Math.PI * 2 + .01; a += Math.PI / 48) {
          const wob = Math.sin(a * (3 + k) + J.t * (1.3 + k * .7)) * (6 + J.level * 26) + Math.cos(a * (2 + k) - J.t * 1.1) * (4 + J.level * 14);
          const r = R * (1 - k * .09) + wob, x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
          a === 0 ? g.moveTo(x, y) : g.lineTo(x, y);
        }
        const fill = g.createRadialGradient(cx - R * .3, cy - R * .35, R * .1, cx, cy, R * 1.1);
        fill.addColorStop(0, `hsla(${hue + 20 + k * 40},100%,${88 - k * 8}%,.95)`);
        fill.addColorStop(.55, `hsla(${hue + k * 50},90%,${55 - k * 5}%,.75)`);
        fill.addColorStop(1, `hsla(${hue + 130 + k * 20},90%,40%,.55)`);
        g.globalCompositeOperation = k ? "screen" : "source-over"; g.fillStyle = fill; g.fill();
      }
      g.globalCompositeOperation = "source-over";
      if (J.state === "think") {                                // a thin ring that spins while the engine decides
        g.strokeStyle = `hsla(${hue},100%,70%,.85)`; g.lineWidth = 5; g.beginPath();
        g.arc(cx, cy, R * 1.25, J.t * 4, J.t * 4 + Math.PI * .6); g.stroke();
      }
      J.raf = requestAnimationFrame(frame);
    };
    J.raf = requestAnimationFrame(frame);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", build); else build();
  window.QuidVoice = { open: openJ, close: closeJ, say: heard, state: () => ({ open: J.open, mode: J.mode, state: J.state, caption: el.cap ? el.cap.textContent : "" }) };
})();
