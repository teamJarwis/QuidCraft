/* Advanced layer behaviour: command palette, shortcuts, tilt, spotlight, magnet, progress bar, confetti, background warp. */
/* ================= Advanced layer (behaviour) =================
   Everything here is additive: it reads the page, never the pricing state, and every handler is delegated so it
   keeps working as views re-render. Reduced motion turns off the tilt, magnet and confetti, never the palette. */
(function(){
  const RM=()=>matchMedia("(prefers-reduced-motion:reduce)").matches, FINE=matchMedia("(pointer:fine)").matches;
  const $1=s=>document.querySelector(s), go=k=>{ if(location.hash!=="#"+k) location.hash="#"+k; };
  const toast=msg=>{ const t=document.createElement("div"); t.className="toast"; t.setAttribute("role","status"); t.textContent=msg; document.body.appendChild(t);
    setTimeout(()=>{ t.classList.add("out"); setTimeout(()=>t.remove(),320); },1500); };
  const isMac=/Mac|iPhone|iPad/.test(navigator.platform), MOD=isMac?"⌘":"Ctrl";

  /* ---- command palette ---- */
  const kb=document.createElement("button"); kb.type="button"; kb.className="kbtn"; kb.setAttribute("aria-label","Open command palette");
  kb.innerHTML='<span class="lbl">Jump</span><kbd>'+MOD+' K</kbd>'; $1("header.top").appendChild(kb);
  const pal=document.createElement("div"); pal.className="pal"; pal.hidden=true;
  pal.innerHTML='<div class="box" role="dialog" aria-modal="true" aria-label="Command palette"><input type="text" placeholder="Go to a page or run an action…" aria-label="Search pages and actions" role="combobox" aria-expanded="true" aria-controls="palList"><ul id="palList" role="listbox"></ul><div class="foot"><span>↑↓ to move</span><span>Enter to open</span><span>Esc to close</span><span>Alt + 1–9 jumps straight to a page</span></div></div>';
  document.body.appendChild(pal);
  const inp=pal.querySelector("input"), ul=pal.querySelector("ul");
  const pages=()=>NAVS().map((k,i)=>{ const a=document.querySelector('nav a[href="#'+k+'"]'); const sm=a&&a.querySelector("small");
    const name=a?[...a.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join("").trim():k;
    return {label:name, sub:sm?sm.textContent:(k==="home"?"Scores at a glance":k==="negotiate"?"Haggle with the seller yourself":""), rn:ROMANS[i], key:i<9?"Alt "+(i+1):"", run:()=>go(k)}; });
  const clickText=(sel,txt)=>{ const b=[...document.querySelectorAll(sel)].find(x=>x.textContent.trim()===txt); if(b){ b.click(); return true; } return false; };
  const actions=()=>[
    {label:"Start a new negotiation", sub:"Clears the chat and begins again", rn:"✦", run:()=>{ go("negotiate"); setTimeout(()=>{ const b=$1("#again"); if(b) b.click(); },120); }},
    {label:"See the deal as the buyer", sub:"Hide cost, floor and profit", rn:"✦", run:()=>{ go("negotiate"); setTimeout(()=>{ if(clickText(".viewsw .seg button","Buyer")) toast("Viewing as the buyer"); },160); }},
    {label:"See the deal as the store owner", sub:"Show cost, floor and profit", rn:"✦", run:()=>{ go("negotiate"); setTimeout(()=>{ if(clickText(".viewsw .seg button","Store owner")) toast("Viewing as the store owner"); },160); }},
    {label:"Talk to the seller", sub:"Jump into the chat box ( / )", rn:"✦", run:()=>{ go("negotiate"); setTimeout(()=>{ const t=$1("#txt"); if(t) t.focus(); },160); }},
    {label:"Replay the intro", sub:"The warp-in you saw on load", rn:"✦", run:()=>window.replayIntro&&window.replayIntro()},
  ];
  let items=[], sel=0, opener=null;
  const render=()=>{ const q=inp.value.trim().toLowerCase();
    items=[...pages(),...actions()].filter(x=>!q||(x.label+" "+x.sub).toLowerCase().includes(q));
    sel=Math.min(sel,Math.max(0,items.length-1));
    ul.innerHTML=items.length?items.map((x,i)=>'<li role="option" id="po'+i+'" aria-selected="'+(i===sel)+'" data-i="'+i+'"><span class="rn">'+x.rn+'</span><span><b>'+esc(x.label)+'</b><small>'+esc(x.sub||"")+'</small></span>'+(x.key?'<kbd>'+x.key+'</kbd>':'<span></span>')+'</li>').join(""):'<li class="empty" aria-disabled="true">Nothing matches “'+esc(inp.value)+'”</li>';
    inp.setAttribute("aria-activedescendant",items.length?"po"+sel:""); const on=ul.querySelector('[aria-selected="true"]'); if(on) on.scrollIntoView({block:"nearest"}); };
  const open=()=>{ if(!pal.hidden) return; opener=document.activeElement; pal.hidden=false; inp.value=""; sel=0; render(); inp.focus(); };
  const close=()=>{ if(pal.hidden) return; pal.hidden=true; if(opener&&opener.focus) opener.focus(); };
  const run=i=>{ const x=items[i]; if(!x) return; close(); x.run(); };
  kb.addEventListener("click",open);
  pal.addEventListener("click",e=>{ if(e.target===pal) return close(); const li=e.target.closest("li[data-i]"); if(li) run(+li.dataset.i); });
  ul.addEventListener("mousemove",e=>{ const li=e.target.closest("li[data-i]"); if(li&&+li.dataset.i!==sel){ sel=+li.dataset.i; render(); } });
  inp.addEventListener("input",()=>{ sel=0; render(); });
  inp.addEventListener("keydown",e=>{ if(e.key==="ArrowDown"){ e.preventDefault(); sel=(sel+1)%Math.max(1,items.length); render(); }
    else if(e.key==="ArrowUp"){ e.preventDefault(); sel=(sel-1+items.length)%Math.max(1,items.length); render(); }
    else if(e.key==="Enter"){ e.preventDefault(); run(sel); } else if(e.key==="Escape"){ e.preventDefault(); close(); }
    else if(e.key==="Tab"){ e.preventDefault(); } });
  document.addEventListener("keydown",e=>{
    if((e.ctrlKey||e.metaKey)&&!e.altKey&&e.key.toLowerCase()==="k"){ e.preventDefault(); pal.hidden?open():close(); return; }
    if(e.altKey&&!e.ctrlKey&&!e.metaKey&&/^Digit[1-9]$/.test(e.code)){ const k=NAVS()[+e.code.slice(5)-1]; if(k){ e.preventDefault(); close(); go(k);
        const a=document.querySelector('nav a[href="#'+k+'"]'); toast((ROMANS[NAVS().indexOf(k)]||"")+"  "+(a?[...a.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join("").trim():k)); } } });

  /* ---- tilt with glare on the hero figures ---- */
  const TILT=".hcard, .pt, .tag-wrap .tag:not(.idle), .chero, .cv-frame";
  if(FINE){ let cur=null;
    document.addEventListener("pointermove",e=>{ if(RM()) return; const el=e.target.closest&&e.target.closest(TILT);
      if(cur&&cur!==el){ cur.classList.remove("live"); cur.style.setProperty("--rx","0deg"); cur.style.setProperty("--ry","0deg"); cur=null; }
      if(!el) return; cur=el; el.classList.add("tilt","live"); const r=el.getBoundingClientRect(), x=(e.clientX-r.left)/r.width, y=(e.clientY-r.top)/r.height;
      const m=el.classList.contains("cv-frame")?3:6;
      el.style.setProperty("--ry",((x-.5)*m*2).toFixed(2)+"deg"); el.style.setProperty("--rx",((.5-y)*m*2).toFixed(2)+"deg");
      el.style.setProperty("--gx",(x*100).toFixed(1)+"%"); el.style.setProperty("--gy",(y*100).toFixed(1)+"%"); },{passive:true});
    document.addEventListener("pointerleave",()=>{ if(cur){ cur.classList.remove("live"); cur.style.setProperty("--rx","0deg"); cur.style.setProperty("--ry","0deg"); cur=null; } });
  }

  /* ---- spotlight on list cards ---- */
  const SPOT=".mtc, .cv-index a, .scenecard, .citem, .flow li, .pal li";
  document.addEventListener("pointermove",e=>{ const el=e.target.closest&&e.target.closest(SPOT); if(!el) return; el.classList.add("spot");
    const r=el.getBoundingClientRect(); el.style.setProperty("--sx",(e.clientX-r.left)+"px"); el.style.setProperty("--sy",(e.clientY-r.top)+"px"); },{passive:true});

  /* ---- magnetic primary buttons ---- */
  const MAG=".cv-cta, .kbtn, .viewsw .seg button";
  if(FINE){ let m=null;
    document.addEventListener("pointermove",e=>{ if(RM()) return; const el=e.target.closest&&e.target.closest(MAG);
      if(m&&m!==el){ m.style.transform=""; m=null; } if(!el) return; m=el; el.classList.add("mag");
      const r=el.getBoundingClientRect(), dx=e.clientX-(r.left+r.width/2), dy=e.clientY-(r.top+r.height/2);
      el.style.transform="translate("+(dx*.22).toFixed(1)+"px,"+(dy*.3).toFixed(1)+"px)"; },{passive:true}); }

  /* ---- reading progress for whichever panel is scrolling ---- */
  const bar=document.createElement("div"); bar.className="rprog"; bar.setAttribute("aria-hidden","true"); document.body.appendChild(bar);
  const prog=()=>{ const s=document.querySelector("#view .side"); let p=0;
    if(s&&s.scrollHeight>s.clientHeight+4) p=s.scrollTop/(s.scrollHeight-s.clientHeight);
    else { const d=document.documentElement; if(d.scrollHeight>innerHeight+4) p=scrollY/(d.scrollHeight-innerHeight); }
    bar.style.setProperty("--p",Math.max(0,Math.min(1,p)).toFixed(3)); };
  document.addEventListener("scroll",prog,{capture:true,passive:true}); addEventListener("hashchange",()=>setTimeout(prog,60));


  /* ---- the Results page keeps the doorway's warp drifting slowly behind it ---- */
  const bg=document.createElement("canvas"); bg.className="bgwarp"; bg.setAttribute("aria-hidden","true"); document.body.prepend(bg);
  const bx=bg.getContext("2d"); let bw,bh,braf=0; const bd=Math.min(2,devicePixelRatio||1);
  const BS=[...Array(320)].map(()=>({x:(Math.random()-.5)*2,y:(Math.random()-.5)*2,z:Math.random()}));
  const bsize=()=>{ bw=bg.width=innerWidth*bd; bh=bg.height=innerHeight*bd; }; bsize(); addEventListener("resize",bsize);
  const bdraw=()=>{ bx.clearRect(0,0,bw,bh);
    for(const s of BS){ const pz=s.z; s.z-=.0016; if(s.z<=.02){ s.x=(Math.random()-.5)*2; s.y=(Math.random()-.5)*2; s.z=1; continue; }
      const k=.5/s.z, x=bw*.6+s.x*bw*k*.5, y=bh*.35+s.y*bh*k*.5, kp=.5/pz, px=bw*.6+s.x*bw*kp*.5, py=bh*.35+s.y*bh*kp*.5, a=Math.min(.9,(1-s.z)*1.2);
      bx.strokeStyle="rgba(255,255,255,"+(a*.8)+")"; bx.lineWidth=(1-s.z)*2.4*bd; bx.beginPath(); bx.moveTo(px,py); bx.lineTo(x,y); bx.stroke(); }
    braf=requestAnimationFrame(bdraw); };
  const bsync=()=>{ const on=document.body.classList.contains("night");
    if(on&&!braf){ if(RM()){ bdraw(); cancelAnimationFrame(braf); braf=-1; } else braf=requestAnimationFrame(bdraw); }
    else if(!on&&braf){ if(braf>0) cancelAnimationFrame(braf); braf=0; } };
  addEventListener("hashchange",()=>setTimeout(bsync,30)); setTimeout(bsync,60);
  document.addEventListener("visibilitychange",()=>{ if(document.hidden&&braf>0){ cancelAnimationFrame(braf); braf=0; } else bsync(); });
  /* ---- confetti the moment a deal is stamped SOLD / PAID ---- */
  const seen=new WeakSet();
  const burst=(x,y)=>{ if(RM()) return; const c=document.createElement("canvas"); c.className="cfx"; document.body.appendChild(c);
    const d=Math.min(2,devicePixelRatio||1); c.width=innerWidth*d; c.height=innerHeight*d; const g=c.getContext("2d");
    const cols=["#c9a24a","#4a2340","#5f7a62","#a8573f","#d4ff24","#ffffff","#2f8a3a","#f3ede1"];
    const P=[...Array(160)].map(()=>{ const a=Math.random()*Math.PI*2, v=6+Math.random()*9; return {x:x*d,y:y*d,vx:Math.cos(a)*v*d,vy:(Math.sin(a)*v-7)*d,r:Math.random()*Math.PI,vr:(Math.random()-.5)*.4,s:(5+Math.random()*7)*d,c:cols[Math.random()*cols.length|0]}; });
    const t0=performance.now(); const f=t=>{ const k=(t-t0)/1600; g.clearRect(0,0,c.width,c.height);
      for(const p of P){ p.vy+=.32*d; p.vx*=.985; p.x+=p.vx; p.y+=p.vy; p.r+=p.vr; g.save(); g.globalAlpha=Math.max(0,1-k); g.translate(p.x,p.y); g.rotate(p.r); g.fillStyle=p.c; g.fillRect(-p.s/2,-p.s/4,p.s,p.s/2); g.restore(); }
      if(k<1) requestAnimationFrame(f); else c.remove(); }; requestAnimationFrame(f); };
  new MutationObserver(()=>{ document.querySelectorAll(".stamp.fresh").forEach(s=>{ if(seen.has(s)) return; seen.add(s);
      if(!/SOLD|PAID/i.test(s.textContent)) return; const r=s.getBoundingClientRect(); burst(r.left+r.width/2,r.top+r.height/2); }); })
    .observe(document.getElementById("view"),{childList:true,subtree:true});
})();
