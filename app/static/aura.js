/* Aurora + background light + Motion toggle, brought back from the pre-zip version and recoloured for the lime theme.
   Hero cards (.tag, .chero, .hcard.ours) get a slow morphing colour layer tinted by the deal state; the page gets two
   drifting lime light pools. Everything animates with transform only, pauses off-screen, in hidden tabs, and with Motion off. */
(function(){
  const view=document.getElementById("view"); if(!view) return;
  const body=document.body;
  /* page background light */
  const fx=document.createElement("div"); fx.className="bgfx"; fx.setAttribute("aria-hidden","true"); fx.innerHTML="<i></i><i></i><i></i>"; body.prepend(fx);

  /* aurora in hero cards */
  const HERO="#view .tag, #view .chero, #view .hcard.ours";
  const io=("IntersectionObserver" in window)?new IntersectionObserver(es=>es.forEach(e=>e.target.classList.toggle("off",!e.isIntersecting)),{threshold:0}):null;
  const stateOf=el=>{
    if(el.classList.contains("tag")){
      let st=""; try{ st=(typeof desk!=="undefined"&&desk)?desk.status:""; }catch(e){}
      if(el.querySelector(".stamp.failed")) return "rej";
      return st==="deal"?"good":/walked|void|fail/.test(st||"")?"rej":st==="closed"?"exp":"";
    }
    if(el.classList.contains("ch-cannot")) return "rej";
    if(el.classList.contains("ch-warn")) return "exp";
    return "good";
  };
  const attach=()=>{
    document.querySelectorAll(HERO).forEach(el=>{
      if(!el.classList.contains("aur-host")){
        el.classList.add("aur-host");
        const a=document.createElement("div"); a.className="aur"; a.setAttribute("aria-hidden","true"); a.innerHTML="<i></i><i></i><i></i><i></i>";
        a.style.setProperty("--t",(performance.now()/1000).toFixed(2));   // resume the drift where it was when a card re-renders
        el.prepend(a); if(io) io.observe(a);
      }
      const st=stateOf(el); if(st) el.setAttribute("data-aur",st); else el.removeAttribute("data-aur");
    });
  };
  /* throttle, not debounce: the demo playback mutates the page constantly, which would postpone a debounce forever */
  let t=0; new MutationObserver(()=>{ if(!t) t=setTimeout(()=>{ t=0; attach(); },120); }).observe(view,{childList:true,subtree:true});
  document.addEventListener("visibilitychange",()=>body.classList.toggle("tab-hidden",document.hidden));

  /* Motion on/off, remembered */
  if(!matchMedia("(prefers-reduced-motion:reduce)").matches){
    let off=false; try{ off=localStorage.getItem("qcMotion")==="off"; }catch(e){}
    const b=document.createElement("button"); b.type="button"; b.id="motionbtn";
    const paint=()=>{ body.classList.toggle("motion-off",off); b.setAttribute("aria-pressed",String(off)); b.innerHTML="<i></i>"+(off?"Motion off":"Motion on");
      b.title=off?"Resume the background animation":"Pause the background animation"; b.setAttribute("aria-label",b.title); };
    b.onclick=()=>{ off=!off; try{ localStorage.setItem("qcMotion",off?"off":"on"); }catch(e){} paint(); };
    body.appendChild(b); paint();
  }
  attach();
})();


/* Custom scrolling for the page's scroll panels (the right-hand results column and the chat):
   native scrollbars are hidden and replaced by a slim glowing lime rail that appears while you scroll or hover and can be
   dragged; a small "Scroll" cue sits at the bottom of a panel that has more below and disappears once you start. */
(function(){
  const view=document.getElementById("view"); if(!view) return;
  const SEL="#view .side, #view .chat", live=new Map();
  const chev='<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const make=sc=>{
    const host=sc.parentElement; if(!host) return;
    if(getComputedStyle(host).position==="static") host.style.position="relative";
    sc.classList.add("qc-scroll");
    const rail=document.createElement("div"); rail.className="qc-rail"; rail.setAttribute("aria-hidden","true"); rail.innerHTML="<i></i>";
    const cue=document.createElement("button"); cue.type="button"; cue.className="qc-cue hide"; cue.setAttribute("aria-label","Scroll down for more"); cue.innerHTML="Scroll"+chev;
    host.append(rail,cue);
    const th=rail.firstChild; let idle=0, raf=0;
    const place=()=>{ cancelAnimationFrame(raf); raf=0;
      if(!sc.isConnected){ rail.remove(); cue.remove(); live.delete(sc); return; }
      const ch=sc.clientHeight, sh=sc.scrollHeight, can=sh>ch+8;
      rail.style.display=can?"":"none";
      const h=Math.max(0,ch-20); rail.style.top=(sc.offsetTop+10)+"px"; rail.style.height=h+"px"; rail.style.left=(sc.offsetLeft+sc.offsetWidth-8)+"px";
      const tH=Math.max(34,h*ch/Math.max(1,sh)), max=sh-ch, y=max>0?(h-tH)*sc.scrollTop/max:0;
      th.style.height=tH+"px"; th.style.transform="translateY("+y.toFixed(1)+"px)";
      cue.style.top=(sc.offsetTop+ch-50)+"px"; cue.style.left=(sc.offsetLeft+sc.offsetWidth/2)+"px";
      cue.classList.toggle("hide",!can||sc.scrollTop>24||sc.scrollTop+ch>=sh-4);
    };
    const req=()=>{ if(!raf) raf=requestAnimationFrame(place); };
    const wake=()=>{ rail.classList.add("on"); clearTimeout(idle); idle=setTimeout(()=>{ if(!rail.classList.contains("drag")) rail.classList.remove("on"); },1100); };
    sc.addEventListener("scroll",()=>{ req(); wake(); },{passive:true});
    sc.addEventListener("pointerenter",()=>{ req(); wake(); });
    cue.addEventListener("click",()=>sc.scrollBy({top:sc.clientHeight*.75,behavior:"smooth"}));
    th.addEventListener("pointerdown",e=>{
      e.preventDefault(); th.setPointerCapture(e.pointerId); rail.classList.add("drag","on");
      const y0=e.clientY, s0=sc.scrollTop, room=Math.max(1,(sc.clientHeight-20)-th.offsetHeight), max=sc.scrollHeight-sc.clientHeight;
      sc.style.scrollBehavior="auto";
      const mv=ev=>{ sc.scrollTop=s0+(ev.clientY-y0)*max/room; };
      const up=()=>{ th.removeEventListener("pointermove",mv); rail.classList.remove("drag"); sc.style.scrollBehavior=""; wake(); };
      th.addEventListener("pointermove",mv); th.addEventListener("pointerup",up,{once:true}); th.addEventListener("pointercancel",up,{once:true});
    });
    if("ResizeObserver" in window) new ResizeObserver(()=>place()).observe(sc);
    live.set(sc,place); place();   // layout changes re-place directly; only scrolling goes through rAF
  };
  const scan=()=>{ document.querySelectorAll(SEL).forEach(sc=>{ if(!live.has(sc)) make(sc); }); live.forEach(req=>req()); };
  let t=0; new MutationObserver(()=>{ if(!t) t=setTimeout(()=>{ t=0; scan(); },150); }).observe(view,{childList:true,subtree:true,characterData:true});
  addEventListener("resize",()=>live.forEach(req=>req()));
  scan();
})();
