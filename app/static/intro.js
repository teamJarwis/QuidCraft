/* Warp intro with the tap-to-enter doorway. Loaded at the very top of <body> so it covers the app while it loads. */
/* Intro on every load: deep blue warp field, QUIDCRAFT flies in from far behind the screen, the tagline lands phrase by
   phrase, then the warp keeps cruising behind a "Tap to enter" doorway until the visitor taps, clicks or presses Enter.
   Entering jumps the warp to hyperspace and fades onto the app, which has been loading underneath the whole time.
   Reduced motion never sees it; add ?skip to the address (handy when recording the demo video) to go straight in.
   Performance notes: the starfield is drawn at reduced resolution in a few batched strokes, frames are skipped on
   high-refresh screens and paused in hidden tabs, the app underneath is not painted while the intro covers it
   (body.intro-on), and the exit animation only uses opacity/transform so it stays on the GPU. */
(function(){ if(matchMedia("(prefers-reduced-motion:reduce)").matches||/[?&](?:skip|judge)\b/.test(location.search)) return;
  try{ if(sessionStorage.getItem("qcIntroSeen")==="1") return; }catch(e){}   /* shown once per visit, not on every page load */
  const body=document.body; body.classList.add("intro-on");
  const failsafe=setTimeout(()=>body.classList.remove("intro-on"),90000);          // the app can never stay hidden if something goes wrong
  const W=document.createElement("div"); W.className="warp"; W.setAttribute("role","dialog"); W.setAttribute("aria-modal","true"); W.setAttribute("aria-label","QuidCraft");
  const word="QuidCraft", tag=["Sweet-talk it.","Bully it.","Lie to it.","The price holds."];
  W.innerHTML='<canvas aria-hidden="true"></canvas><div class="flash"></div><div class="stage"><div class="word" aria-hidden="true">'
    +[...word].map((c,i)=>'<span data-c="'+c+'" style="--i:'+i+';--ry:'+((i-4)*14)+'deg">'+c+'</span>').join("")
    +'</div><div class="wtag">'+tag.map((t,i)=>'<em style="--i:'+i+'">'+t+'</em>').join("")+'</div>'
    +'<button type="button" class="enter-cta"><span class="ring" aria-hidden="true"><i></i></span><b>Tap to enter</b><small>A seller agent that never breaks store policy</small></button></div>';
  body.prepend(W);
  let lock=[]; const doLock=()=>{ if(!W.isConnected) return; lock=[document.querySelector("header.top"),document.getElementById("view")].filter(Boolean); lock.forEach(x=>x.inert=true); };
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",doLock); else doLock();   // the app below parses after this script
  const cv=W.querySelector("canvas"), cx=cv.getContext("2d");
  let w,h,raf,lastT=0,t0=performance.now(),boost=0,going=false;
  /* reduced-resolution canvas: a blurry starfield needs no more, and it cuts the fill cost 2-4x */
  const size=()=>{ const q=Math.min(1,1100/innerWidth); w=cv.width=Math.max(320,Math.round(innerWidth*q)); h=cv.height=Math.max(180,Math.round(innerHeight*q)); }; size(); addEventListener("resize",size);
  const N=300, S=[...Array(N)].map(()=>({x:(Math.random()-.5)*2, y:(Math.random()-.5)*2, z:Math.random()}));
  const B=6, COL=[...Array(B)].map((_,i)=>{ const a=(i+1)/B; return "rgba("+(205+50*a|0)+","+(210+45*a|0)+","+(215+40*a|0)+","+a.toFixed(2)+")"; });
  const draw=t=>{ raf=requestAnimationFrame(draw);
    if(document.hidden) { lastT=0; return; }                                  // nothing to draw in a background tab
    const dt=lastT?t-lastT:16.7; if(dt<14) return; lastT=t;                    // cap at ~60 fps even on 120/144 Hz screens
    const k=Math.min(3,dt/16.7), el=(t-t0)/1000;
    let sp=el<1.6?.004+el*.018:Math.max(.0075,.033-(el-1.6)*.02);            // accelerate, settle, then cruise for as long as the doorway is up
    sp+=boost; if(boost) boost=Math.min(.09,boost*Math.pow(1.12,k)); sp*=k;  // entering: punch to hyperspace
    cx.fillStyle="rgba(4,4,4,"+(boost?.18:.32)+")"; cx.fillRect(0,0,w,h);
    const paths=COL.map(()=>[]);
    for(const s of S){ const pz=s.z; s.z-=sp; if(s.z<=.02){ s.x=(Math.random()-.5)*2; s.y=(Math.random()-.5)*2; s.z=1; continue; }
      const kk=.5/s.z, x=w/2+s.x*w*kk*.5, y=h/2+s.y*h*kk*.5, kp=.5/pz, px=w/2+s.x*w*kp*.5, py=h/2+s.y*h*kp*.5;
      const a=Math.min(1,(1-s.z)*1.4), b=Math.min(B-1,Math.floor(a*B)); paths[b].push(px,py,x,y); }
    const lw=Math.max(.6,w/1100);
    for(let b=0;b<B;b++){ const p=paths[b]; if(!p.length) continue; cx.strokeStyle=COL[b]; cx.lineWidth=(b+.6)/B*2.6*lw; cx.beginPath(); for(let i=0;i<p.length;i+=4){ cx.moveTo(p[i],p[i+1]); cx.lineTo(p[i+2],p[i+3]); } cx.stroke(); }
  };
  raf=requestAnimationFrame(draw);
  const readyT=setTimeout(()=>{ W.classList.add("ready"); },2900);   // no auto-focus ring: Enter, Space or any letter key already enters
  const done=()=>{ cancelAnimationFrame(raf); removeEventListener("resize",size); removeEventListener("keydown",key,true); lock.forEach(x=>x.inert=false); W.remove();
    clearTimeout(failsafe); body.classList.remove("intro-on"); window.__introDone=true; document.dispatchEvent(new Event("qc:intro-done"));
    const v=document.getElementById("view"); if(v) v.focus({preventScroll:true}); };
  const enter=()=>{ if(going) return; going=true; try{ sessionStorage.setItem("qcIntroSeen","1"); }catch(e){} clearTimeout(readyT); W.classList.add("ready","go"); boost=.004; body.classList.remove("intro-on"); setTimeout(done,1080);
    if(!location.hash) location.hash="#home"; };
  const key=e=>{ if(["Enter"," ","Escape"].includes(e.key)||e.key.length===1){ e.preventDefault(); e.stopPropagation(); enter(); } };
  W.addEventListener("click",enter); addEventListener("keydown",key,true);
  window.replayIntro=()=>{ try{ sessionStorage.removeItem("qcIntroSeen"); }catch(e){} location.reload(); };
})();
