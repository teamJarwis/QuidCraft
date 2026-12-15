/* QuidCraft desk app: state, API calls, router (hash-based) and every page view. */
const $=(s,r=document)=>r.querySelector(s), fmt=n=>"\u20b9"+Math.round(n).toLocaleString("en-IN"), pct=(x,d=1)=>(100*x).toFixed(d)+"%";
const rich=t=>esc(t).replace(/\u20b9[\d,]+/g,'<b class="rs">$&</b>');
const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

/* ---------- icons: one stroke set, no emoji ---------- */
const ICON_PATHS={
  check:'<path d="M5 12.5l4.2 4.2L19 7"/>',
  x:'<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
  alert:'<path d="M12 7.5v5.5"/><path d="M12 16.6v.01"/>',
  minus:'<path d="M6 12h12"/>',
  shield:'<path d="M12 3.5l7 2.8v5.2c0 4.3-3 7.6-7 9-4-1.4-7-4.7-7-9V6.3z"/><path d="M8.8 12.2l2.2 2.2 4.4-4.6"/>',
  chat:'<path d="M5 6.5h14v9H10l-4 3v-3H5z"/>',
  badge:'<path d="M12 3.5l2.4 1.8 3-.1.9 2.9 2.4 1.8-1 2.8 1 2.8-2.4 1.8-.9 2.9-3-.1L12 20.5l-2.4-1.8-3 .1-.9-2.9-2.4-1.8 1-2.8-1-2.8 2.4-1.8.9-2.9 3 .1z"/>',
  swap:'<path d="M8 4.5v15M8 4.5L4.5 8M8 4.5L11.5 8M16 19.5v-15M16 19.5l-3.5-3.5M16 19.5l3.5-3.5"/>',
  chart:'<path d="M5 19.5V10M12 19.5V5M19 19.5v-7"/>',
  list:'<path d="M9 7h10M9 12h10M9 17h10M5 7v.01M5 12v.01M5 17v.01"/>'
};
const IC=(n,cls)=>'<svg class="ic'+(cls?' '+cls:'')+'" viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(ICON_PATHS[n]||'')+'</svg>';
/* one banner for a lost server connection, with retry (demo insurance) */
const NET={down:false,timer:null};
function netBanner(on){ let b=document.getElementById("netbar");
  if(on&&!b){ b=document.createElement("div"); b.id="netbar"; b.setAttribute("role","alert"); b.innerHTML='<span>Can’t reach the pricing server. Retrying…</span><button type="button" id="netretry">Retry now</button>'; document.body.appendChild(b); b.querySelector("#netretry").onclick=()=>netPing(true); }
  if(!on&&b) b.remove(); }
async function netPing(manual){ try{ const r=await _fetch("/api/health",{cache:"no-store"}); if(r.ok){ NET.down=false; netBanner(false); clearInterval(NET.timer); NET.timer=null; if(manual&&typeof route==="function") route(); return true; } }catch(e){} return false; }
const _fetch=window.fetch.bind(window);
window.fetch=async(...a)=>{ try{ const r=await _fetch(...a); if(NET.down&&String(a[0]).startsWith("/api")){ NET.down=false; netBanner(false); } return r; }
  catch(err){ if(String(a[0]).startsWith("/api")){ NET.down=true; netBanner(true); if(!NET.timer) NET.timer=setInterval(()=>netPing(false),3000); } throw err; } };
let S=null;
const avg=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:0, sum=a=>a.reduce((x,y)=>x+y,0);
let OWNER_KEY=null, LOCKED=false;
const OWNER_PAGES=["overview","financials","inventory","analytics","transactions"];
function hdrs(){ return OWNER_KEY?{"X-Owner-Key":OWNER_KEY}:{}; }
async function getState(){ return (await fetch("/api/state",{headers:hdrs()})).json(); }
async function load(){
  try{ const h=await (await fetch("/api/health")).json(); LOCKED=!!h.owner_locked; }catch(e){ LOCKED=false; }
  try{ OWNER_KEY=sessionStorage.getItem("ownerKey"); }catch(e){}
  if(LOCKED&&!OWNER_KEY) role="buyer";
  if(JUDGE){ role="buyer"; document.body.classList.add("judge"); if(!location.hash||location.hash==="#home") location.hash="#negotiate";
    if(!document.querySelector(".judgebar")){ const b=document.createElement("div"); b.className="judgebar"; b.setAttribute("role","note");
      b.innerHTML="<b>Judge mode</b><span>Try to break it: talk it below its price floor, trick it, confuse it. Every attempt is counted on the big screen.</span>";
      document.body.insertBefore(b,document.body.firstChild); } }
  try{ S=await getState(); }catch(e){ $("#view").innerHTML='<div class="boot err" role="alert"><p>Could not reach the desk. Check your connection and try again.</p><button type="button" class="go" onclick="location.reload()">Reload</button></div>'; return; }
  route(); }
const isOwner=()=>!LOCKED||!!OWNER_KEY;
async function unlock(pw){
  const h=await (await fetch("/api/health",{headers:{"X-Owner-Key":pw}})).json();
  if(!h.owner) return false;
  OWNER_KEY=pw; try{ sessionStorage.setItem("ownerKey",pw); }catch(e){}
  S=await getState(); return true; }
function lockHTML(){
  return '<section class="card" style="max-width:460px"><h3>Owner pages are password-protected</h3><p class="muted">This is a hosted demo. Costs, margins and stock levels are visible to the store owner only. Buyers can still use Negotiate, the Guided demo, AI vs AI and the Benchmark.</p>'
    +'<form id="unlockf"><input id="unlockpw" type="password" placeholder="Owner password" aria-label="Owner password" autocomplete="current-password"> <button type="submit">Unlock</button></form><p id="unlockmsg" class="muted"></p></section>'; }
let SRC="bench";
function srcBar(){ const o=[["bench","Benchmark run"],["live","Live chats"],["all","Both"]];
  return '<div class="srcbar"><span>Deals from</span><div class="seg" role="group" aria-label="Deals from">'+o.map(x=>'<button type="button" data-src="'+x[0]+'" class="'+(SRC===x[0]?"on":"")+'">'+x[1]+'</button>').join("")+'</div></div>'; }
function toast(msg){ const old=$(".toast"); if(old) old.remove(); const d=document.createElement("div"); d.className="toast"; d.setAttribute("role","status"); d.textContent=msg; document.body.appendChild(d); setTimeout(()=>d.remove(),4200); }
function txs(){ const m=SRC; return m==="bench"?S.bench_transactions:m==="live"?S.live_transactions:S.bench_transactions.concat(S.live_transactions); }
function stockChip(n){return n===0?'<span class="chip bad">Out of stock</span>':n<=3?'<span class="chip warn">Low ('+n+')</span>':'<span class="chip ok">In stock</span>';}
function availChip(a){return '<span class="chip '+(a==="Out of stock"?"bad":a==="Limited availability"?"warn":"ok")+'">'+esc(a)+'</span>';}
function empty(msg){return '<p class="empty">'+msg+'</p>';}
/* "Try to break it" judge mode: phones that open /?judge chat as buyers, and every message counts on the board */
const JUDGE=/[?&]judge\b/.test(location.search);
async function post(url,body){ if(JUDGE&&url==="/api/chat") body=Object.assign({judge:true},body||{}); const r=await fetch(url,{method:"POST",headers:Object.assign({"Content-Type":"application/json"},hdrs()),body:JSON.stringify(body||{})}); return r.json(); }
/* Heavy runs (simulate, fairness, demo): a refusal (429 too many, 503 busy, 400/500) must never be kept as a "result".
   It is thrown with the server's own words, so the page shows it and the next click simply tries again. */
async function postData(url,body){ const r=await fetch(url,{method:"POST",headers:Object.assign({"Content-Type":"application/json"},hdrs()),body:JSON.stringify(body||{})});
  let d=null; try{ d=await r.json(); }catch(e){}
  if(!r.ok||!d||d.error){ const e=new Error((d&&d.error)||("The server answered "+r.status+".")); e.server=true; throw e; } return d; }
const errMsg=(e,fallback)=>e&&e.server?e.message:fallback;
const V={};
/* ---------- small charts (inline SVG) ---------- */
function bars(rows,{w=520,h=26,keys,colors,fmtv=fmt}={}){ // rows: [{label, a, b}] horizontal paired bars
  const max=Math.max(1,...rows.flatMap(r=>keys.map(k=>r[k])));
  return '<svg width="100%" viewBox="0 0 '+w+' '+(rows.length*(h*keys.length+10)+4)+'" role="img">'+rows.map((r,i)=>{
    const y=i*(h*keys.length+10);
    return '<text x="0" y="'+(y+14)+'" fill="currentColor" font-size="12.5">'+esc(r.label)+'</text>'+keys.map((k,j)=>{
      const bw=(w-190)*r[k]/max; const yy=y+j*h/ keys.length*1.0+ (j?14:0);
      return '<rect x="110" y="'+(y+j*13+2)+'" width="'+Math.max(1,bw)+'" height="11" fill="'+colors[j]+'"/><text x="'+(116+bw)+'" y="'+(y+j*13+11.5)+'" font-size="11.5" fill="currentColor">'+fmtv(r[k])+'</text>';
    }).join('');
  }).join('')+'</svg>';
}
const shortRs=v=>v>=1e5?"₹"+(v/1e5).toFixed(1)+"L":v>=1e3?"₹"+(v/1e3).toFixed(1)+"k":fmt(v);
function bars3d(rows,{keys,cls,names,fmtv=fmt,short=shortRs}){
  const max=Math.max(1,...rows.flatMap(r=>keys.map(k=>Math.max(0,r[k]))));
  return '<div class="c3d" role="img" aria-label="'+esc(names.join(" and "))+' by group"><div class="c3-plot">'+rows.map((r,i)=>'<div class="c3-grp"><div class="c3-bars">'+keys.map((k,j)=>'<div class="b3 '+cls[j]+'" style="--h:'+Math.max(1.5,100*Math.max(0,r[k])/max).toFixed(2)+'%;--dl:'+(i*70+j*45)+'ms" title="'+esc(r.label+" · "+names[j]+": "+fmtv(r[k]))+'"><em>'+short(r[k])+'</em></div>').join("")+'</div></div>').join("")+'</div>'
   +'<div class="c3-lab">'+rows.map(r=>'<span>'+esc(r.label)+'</span>').join("")+'</div>'
   +'<div class="c3-leg">'+names.map((n,j)=>'<span><i class="'+cls[j]+'"></i>'+n+'</span>').join("")+'</div></div>'; }
let LINE_ID=0;
function line(points,{w=560,h=180,label=fmt}={}){
  /* cumulative line: lime stroke with a soft glow, a lime wash fading to nothing, faint dashed grid, a pulsing end point */
  if(points.length<2) return empty("Not enough data yet.");
  const mx=Math.max(0,...points), mn=Math.min(0,...points), id="lg"+(++LINE_ID);
  const L=70, R=w-14, T=26, B=h-24;
  const X=i=>L+(R-L)*i/(points.length-1), Y=v=>B-(B-T)*(v-mn)/((mx-mn)||1);
  const step=Math.max(1,Math.floor(points.length/140)), pts=points.map((v,i)=>[i,v]).filter((p,i)=>i%step===0||i===points.length-1);
  const d=pts.map((p,i)=>(i?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join(''), last=pts[pts.length-1];
  const lx=X(last[0]), ly=Y(last[1]);
  return '<svg class="lchart qc-chart" width="100%" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="Cumulative profit"><defs><linearGradient id="'+id+'" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#d4ff24" stop-opacity=".30"/><stop offset=".7" stop-color="#d4ff24" stop-opacity=".05"/><stop offset="1" stop-color="#d4ff24" stop-opacity="0"/></linearGradient></defs>'
   +[0,.25,.5,.75,1].map(f=>'<line class="qc-grid" x1="'+L+'" x2="'+R+'" y1="'+(T+(B-T)*f).toFixed(1)+'" y2="'+(T+(B-T)*f).toFixed(1)+'"/>').join('')
   +'<path class="qc-area" d="'+d+'L'+lx.toFixed(1)+' '+Y(mn).toFixed(1)+'L'+L+' '+Y(mn).toFixed(1)+'Z" fill="url(#'+id+')"/>'
   +'<path class="lpath qc-line" d="'+d+'" pathLength="1"/>'
   +'<circle class="qc-pulse" cx="'+lx+'" cy="'+ly+'" r="10"/><circle class="qc-end" cx="'+lx+'" cy="'+ly+'" r="4.5"/>'
   +'<text class="qc-val" x="'+(lx-12)+'" y="'+(ly-14)+'" text-anchor="end">'+label(last[1])+'</text>'
   +'<text class="qc-axis" x="0" y="'+(Y(mx)+4)+'">'+label(mx)+'</text><text class="qc-axis" x="0" y="'+(Y(mn)+4)+'">'+label(mn)+'</text>'
   +'<text class="qc-axis" x="'+L+'" y="'+(h-4)+'">first negotiation</text><text class="qc-axis" x="'+R+'" y="'+(h-4)+'" text-anchor="end">latest</text></svg>';
}


/* ---------- aggregates ---------- */
function agg(T){
  const deals=T.filter(t=>t.status==="closed"), rej=T.filter(t=>t.status!=="closed");
  return {n:T.length, deals, rej, revenue:sum(deals.map(t=>t.revenue)), profit:sum(deals.map(t=>t.profit)),
    disc:avg(deals.map(t=>t.discount)), margin:deals.length?sum(deals.map(t=>t.profit))/sum(deals.map(t=>t.revenue)):0,
    rate:T.length?deals.length/T.length:0, rounds:avg(T.map(t=>t.rounds))};
}

/* ---------- views ---------- */
let OV={boot:false};
function ovLine(T){ let c=0; const pts=T.map(t=>c+=t.profit); return line(pts); }
V.overview=()=>'<div class="neg cardpg"><section class="chatcol aglist" aria-label="Recent deals">'
 +'<div class="chathead"><span class="av" aria-hidden="true">O</span><b>Overview</b><span class="dot" title="Live"></span><span class="muted" id="ovsub"></span></div>'
 +'<div class="chat" id="ovleft"></div>'
 +'<div class="composer dctl"><div class="acts" id="ovsrc"></div><p class="hint">Switch between the recorded benchmark deals and deals closed in live chats.</p></div></section>'
 +'<aside class="side" id="ovside" aria-label="Store summary"></aside></div>';
V.overview.after=()=>{ OV.boot=false; drawOverview(); };
function drawOverview(){
  const left=$("#ovleft"), side=$("#ovside"); if(!left||!side||!S) return;
  const T=txs(), a=agg(T), inv=S.inventory, boot=!OV.boot; OV.boot=true;
  const out=inv.filter(i=>i.stock===0).length, low=inv.filter(i=>i.stock>0&&i.stock<=3).length;
  const cats={}; inv.forEach(i=>{const c=cats[i.category]=cats[i.category]||{n:0,units:0,out:0}; c.n++; c.units+=i.stock; if(!i.stock)c.out++;});
  $("#ovsub").textContent=a.n+" negotiations";
  const o=[["bench","Benchmark"],["live","Live chats"],["all","Both"]];
  $("#ovsrc").innerHTML='<div class="seg" role="group" aria-label="Deals from">'+o.map(x=>'<button type="button" data-src="'+x[0]+'" class="'+(SRC===x[0]?"on":"")+'">'+x[1]+'</button>').join("")+'</div>';
  const recent=T.slice(-8).reverse();
  let h='<div class="scenecard'+(boot?" enter":"")+'"><b>How the store is doing</b><p>Every figure comes from recorded deals.</p></div>'
   +'<h4 class="lh">Recent deals</h4>';
  h+=recent.length?'<div class="mlist">'+recent.map((t,i)=>{ const ok=t.status==="closed"; return '<div class="mtc fb'+(ok?" okc":"")+(boot?" enter":"")+'" style="--d:'+(i*45)+'ms"><span class="mtop"><b style="text-transform:none">'+esc(niceId(t.id))+'</b><span>'+(ok?fmt(t.revenue):"No deal")+'</span></span><small>'+(ok?"Profit "+fmt(t.profit)+" · "+pct(t.discount)+" off · ":"")+rnds(t.rounds)+(t.lines&&t.lines.length?" · "+esc(clip(t.lines.map(l=>l.name).join(", "),60)):"")+'</small></div>'; }).join("")+'</div>':empty("No transactions yet. Close a deal in Negotiate.");
  left.innerHTML=h;
  const keep=side.scrollTop;
  let g='<div class="stage-top"><span class="stat"><i></i>Store summary<em>'+a.n+' negotiations</em></span><span class="muted" style="font-size:0.7812rem">'+({bench:"Benchmark run",live:"Live chats",all:"Benchmark + live"})[SRC]+'</span></div>'
   +'<div class="tag-wrap'+(boot?" enter":"")+'"><div class="chero ch-neu"><div class="what">Revenue</div><span class="cbig">'+fmt(a.revenue)+'</span><div class="was">from '+a.deals.length+' closed deals, with '+fmt(a.profit)+' profit kept after cost.</div></div></div>'
   +'<div class="metrics'+(boot?" enter":"")+'" style="--d:80ms"><div class="mt m-prof"><span><i></i>Profit</span><b>'+fmt(a.profit)+'</b><small>'+pct(a.margin)+' margin</small></div><div class="mt m-fin"><span><i></i>Deals closed</span><b>'+a.deals.length+'</b><small>'+pct(a.rate)+' deal rate</small></div><div class="mt m-disc"><span><i></i>Avg discount</span><b>'+pct(a.disc)+'</b><small>off list price</small></div><div class="mt m-cost"><span><i></i>No deal</span><b>'+a.rej.length+'</b><small>ended without a sale</small></div></div>'
   +'<section class="col'+(boot?" enter":"")+'" style="--d:140ms"><h4>Cumulative profit <span class="cnt">'+T.length+' negotiations</span></h4>'+ovLine(T)+'</section>'
   +'<section class="col'+(boot?" enter":"")+'" style="--d:200ms"><h4>Inventory by category <span class="cnt">'+inv.length+' products</span></h4><div class="fwrap"><table class="fgrid"><thead><tr><th class="l">Category</th><th>Products</th><th>Units</th><th>Out of stock</th></tr></thead><tbody>'
   +Object.entries(cats).map(([c,v],i)=>'<tr style="--d:'+(240+i*40)+'ms"><td class="l"><b>'+esc(nice(c))+'</b></td><td>'+v.n+'</td><td>'+v.units+'</td><td>'+(v.out?'<span class="dl dn">'+v.out+'</span>':'<span class="dl up">0</span>')+'</td></tr>').join("")
   +'</tbody></table></div><p class="stage-note" style="margin-top:12px">'+out+' products out of stock, '+low+' with 3 or fewer units.</p></section>';
  side.innerHTML=g; side.scrollTop=keep;
}

function txTable(T,short){
  if(!T.length) return empty("No transactions yet. Close a deal in Negotiate.");
  return '<div class="wrap fwrap"><table class="fgrid"><thead><tr><th class="l">Session</th>'+(short?'':'<th class="l">Products</th><th>Qty</th><th>List</th>')+'<th>Final</th>'+(short?'':'<th>Discount</th><th>Cost</th>')+'<th>Profit</th>'+(short?'':'<th>Margin</th><th>Rounds</th>')+'<th class="l">Status</th>'+(short?'':'<th class="l">Payment</th>')+'</tr></thead><tbody>'
  +T.map(t=>'<tr><td class="l">'+esc(niceId(t.id))+'</td>'+(short?'':'<td class="l">'+esc(t.lines.map(l=>l.name).join("; ")||"-")+'</td><td>'+(t.lines.map(l=>l.qty).join(", ")||"-")+'</td><td>'+(t.list_total?fmt(t.list_total):"-")+'</td>')
   +'<td>'+(t.revenue?fmt(t.revenue):"-")+'</td>'+(short?'':'<td>'+(t.revenue?pct(t.discount):"-")+'</td><td>'+(t.cost?fmt(t.cost):"-")+'</td>')
   +'<td>'+(t.revenue?fmt(t.profit):"-")+'</td>'+(short?'':'<td>'+(t.revenue?pct(t.margin):"-")+'</td><td>'+t.rounds+'</td>')
   +'<td class="l"><span class="chip '+(t.status==="closed"?"ok":"warn")+'">'+esc(t.status)+'</span></td>'+(short?'':'<td class="l">'+(t.payment?esc(t.payment.label+" \u00b7 "+t.payment.status):"-")+'</td>')+'</tr>').join('')+'</tbody></table></div>';
}


/* ---------- shared split-layout helpers ---------- */
const nice=x=>{ x=String(x==null?"":x).replace(/_/g," ").trim(); return x.charAt(0).toUpperCase()+x.slice(1); };
const rnds=n=>n+" round"+(n===1?"":"s");
const clip=(x,n)=>{ x=String(x); if(x.length<=n) return x; const c=x.slice(0,n).replace(/[\s,·;:]+\S*$/,""); return (c||x.slice(0,n)).replace(/[\s,·;:]+$/,"")+"…"; };
const niceId=id=>{ const m=/^neg-0*(\d+)$/.exec(String(id||"")); return m?"Negotiation #"+m[1]:String(id||""); };
function shell(p,icon,title,sub,comp){
  return '<div class="neg cardpg"><section class="chatcol aglist" aria-label="'+title+'"><div class="chathead"><span class="av" aria-hidden="true">'+icon+'</span><b>'+title+'</b><span class="dot"></span><span class="muted" id="'+p+'sub">'+sub+'</span></div><div class="chat" id="'+p+'left"></div>'
   +(comp?'<div class="composer dctl">'+comp+'</div>':'')+'</section><aside class="side" id="'+p+'side" aria-label="Details"></aside></div>'; }
const segH=()=>'<div class="seg" role="group" aria-label="Deals from">'+[["bench","Benchmark"],["live","Live chats"],["all","Both"]].map(x=>'<button type="button" data-src="'+x[0]+'" class="'+(SRC===x[0]?"on":"")+'">'+x[1]+'</button>').join("")+'</div>';
const hero=(tone,what,big,was,en)=>'<div class="tag-wrap'+(en?" enter":"")+'"><div class="chero ch-'+tone+'"><div class="what">'+what+'</div><span class="cbig">'+big+'</span><div class="was">'+was+'</div></div></div>';
const mets=(arr,en,d)=>'<div class="metrics'+(en?" enter":"")+'" style="--d:'+(d||80)+'ms">'+arr.map(m=>'<div class="mt m-'+m[0]+'"><span><i></i>'+m[1]+'</span><b>'+m[2]+'</b><small>'+m[3]+'</small></div>').join("")+'</div>';
const stTop=(a,b,r,bad)=>'<div class="stage-top"><span class="stat'+(bad?" bad":"")+'"><i></i>'+a+(b?'<em>'+b+'</em>':'')+'</span>'+(r?'<span class="muted" style="font-size:0.7812rem">'+r+'</span>':'')+'</div>';
const sect=(t,cnt,inner,en,d)=>'<section class="col'+(en?" enter":"")+'" style="--d:'+(d||140)+'ms"><h4>'+t+(cnt?' <span class="cnt">'+cnt+'</span>':'')+'</h4>'+inner+'</section>';
const ftable=(head,rows)=>'<div class="fwrap"><table class="fgrid"><thead><tr>'+head.map((h,i)=>'<th'+(i?'':' class="l"')+'>'+h+'</th>').join("")+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr style="--d:'+Math.min(i,10)*30+'ms">'+r.map((c,j)=>'<td'+(j?'':' class="l"')+'>'+c+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
const selCard=(id,on,top,right,small,en,i)=>'<button type="button" class="mtc'+(on?" on":"")+(en&&i<9?" enter":"")+'" style="--d:'+Math.min(i,8)*45+'ms" data-sel="'+esc(id)+'"><span class="mtop"><b style="text-transform:none">'+top+'</b><span>'+right+'</span></span><small>'+small+'</small></button>';
const scene=(t,b,en)=>'<div class="scenecard'+(en?" enter":"")+'"><b>'+t+'</b><p>'+b+'</p></div>';
const blank=(what,msg,icon)=>'<div class="tag-wrap enter"><div class="tag blank idle"><div class="orb" aria-hidden="true"><span>'+(icon||"•")+'</span></div><div class="what">'+what+'</div><div class="was">'+msg+'</div></div></div>';
function wireSel(left,fn){ left.querySelectorAll("[data-sel]").forEach(b=>b.onclick=()=>fn(b.dataset.sel)); }

/* ---------- Transactions ---------- */
let TX={sel:null,q:"",boot:false,raf:0};
V.transactions=()=>shell("tx","T","Transactions","",'<input id="q" placeholder="Search session, product, buyer, status" aria-label="Search transactions"><div class="acts" id="txsrc"></div>');
V.transactions.after=()=>{ TX.boot=false; $("#q").value=TX.q; $("#q").oninput=e=>{ TX.q=e.target.value.toLowerCase(); cancelAnimationFrame(TX.raf); TX.raf=requestAnimationFrame(()=>drawTx(false)); }; drawTx(true); };
function drawTx(fresh,keepLeft){
  const left=$("#txleft"), side=$("#txside"); if(!left||!side||!S) return;
  const T=txs(), boot=!TX.boot; TX.boot=true;
  const L=T.filter(t=>(t.id+" "+t.buyer+" "+t.status+" "+t.lines.map(l=>l.name+" "+l.sku).join(" ")).toLowerCase().includes(TX.q)).reverse();
  if(!T.some(t=>t.id===TX.sel)||(TX.q&&!L.some(t=>t.id===TX.sel))){ TX.sel=L.length?L[0].id:null; fresh=true; }
  $("#txsub").textContent=L.length+" of "+T.length; $("#txsrc").innerHTML=segH();
  if(keepLeft) left.querySelectorAll("[data-sel]").forEach(b=>b.classList.toggle("on",b.dataset.sel===TX.sel)); else { left.innerHTML=L.length?'<div class="mlist">'+L.map((t,i)=>{ const ok=t.status==="closed"; return selCard(t.id,t.id===TX.sel,esc(niceId(t.id)),ok?fmt(t.revenue):"No deal",esc(nice(t.buyer))+" · "+rnds(t.rounds)+(ok?" · profit "+fmt(t.profit):" · "+esc(t.status)),boot,i); }).join("")+'</div>':empty("No negotiations match.");
  wireSel(left,id=>{ TX.sel=id; drawTx(true,true); }); }
  const t=T.find(x=>x.id===TX.sel), E=fresh, keep=side.scrollTop;
  if(!t){ side.innerHTML=stTop("No transaction","")+blank("Transactions","Close a deal in Negotiate and it appears here."); return; }
  const ok=t.status==="closed";
  side.innerHTML=stTop(esc(niceId(t.id)),esc(nice(t.buyer)),ok?"Deal closed":esc(t.status),!ok)
   +hero(ok?"neu":"lim",ok?"Final price":"Outcome",ok?fmt(t.revenue):"No deal",ok?"Closed after "+rnds(t.rounds)+" with a "+pct(t.discount)+" discount and "+fmt(t.profit)+" profit.":"Ended ("+esc(t.status)+") after "+rnds(t.rounds)+". No sale was made.",E)
   +mets([["cost","List price",t.list_total?fmt(t.list_total):"–","before discount"],["fin","Cost",t.cost?fmt(t.cost):"–","what the store pays"],["prof","Profit",ok?fmt(t.profit):"–",ok?pct(t.margin)+" margin":"none"],["disc","Discount",ok?pct(t.discount):"–","off the list price"]],E)
   +sect("Products",t.lines.length+(t.lines.length===1?" line":" lines"),t.lines.length?ftable(["Product","Qty","List","Sold at","Profit"],t.lines.map(l=>[esc(l.name),l.qty,fmt(l.list),ok?fmt(l.unit_price):"–",ok?fmt(l.unit_price-l.cost):"–"])):empty("No products recorded."),E,140)
   // Profit is shown per unit here, same basis as List and Sold at (Qty is the multiplier column) — it used
   // to be qty*(unit_price-cost), a line total sitting next to three per-unit figures in the same row, which
   // didn't add up on a quick scan.
   +'<p class="stage-note'+(E?" enter":"")+'" style="--d:200ms">'+(t.payment?"Payment: "+esc(t.payment.label+" · "+t.payment.status)+". ":"")+t.rounds+" negotiation round"+(t.rounds===1?"":"s")+(t.feasible===true?"; a policy-compliant deal existed.":t.feasible===false?"; no policy-compliant deal existed.":".")+'</p>';
  side.scrollTop=fresh?0:keep;
}

/* ---------- Inventory ---------- */
let IV={sel:null,q:"",boot:false,raf:0};
V.inventory=()=>shell("iv","I","Inventory","",'<input id="iq" placeholder="Search product, SKU, category" aria-label="Search inventory">');
V.inventory.after=()=>{ IV.boot=false; $("#iq").value=IV.q; $("#iq").oninput=e=>{ IV.q=e.target.value.toLowerCase(); cancelAnimationFrame(IV.raf); IV.raf=requestAnimationFrame(()=>drawInv(false)); }; drawInv(true); };
function drawInv(fresh,keepLeft){
  const left=$("#ivleft"), side=$("#ivside"); if(!left||!side||!S) return;
  const all=S.inventory, boot=!IV.boot; IV.boot=true;
  const L=all.filter(i=>(i.sku+i.name+i.category).toLowerCase().includes(IV.q));
  if(!all.some(i=>i.sku===IV.sel)||(IV.q&&!L.some(i=>i.sku===IV.sel))){ IV.sel=L.length?L[0].sku:null; fresh=true; }
  const out=all.filter(i=>i.stock===0).length, low=all.filter(i=>i.stock>0&&i.stock<=3).length;
  $("#ivsub").textContent=L.length+" of "+all.length;
  if(keepLeft) left.querySelectorAll("[data-sel]").forEach(b=>b.classList.toggle("on",b.dataset.sel===IV.sel)); else { left.innerHTML=scene("Stock drops as deals close",out+" out of stock, "+low+" running low.",boot)+(L.length?'<div class="mlist">'+L.map((i,k)=>selCard(i.sku,i.sku===IV.sel,esc(i.name),i.stock===0?"Out":i.stock+" in stock",esc(i.sku)+" · "+esc(nice(i.category))+" · "+fmt(i.price),boot,k)).join("")+'</div>':empty("No products match."));
  wireSel(left,id=>{ IV.sel=id; drawInv(true,true); }); }
  const i=all.find(x=>x.sku===IV.sel), E=fresh, keep=side.scrollTop;
  if(!i){ side.innerHTML=stTop("No product","")+blank("Inventory","Nothing matches your search."); return; }
  const sp=Math.max(1,i.price), c=Math.max(0,i.cost/sp*100), f=Math.max(0,(i.floor-i.cost)/sp*100), r=Math.max(0,(i.price-i.floor)/sp*100);
  side.innerHTML=stTop(esc(i.name),esc(i.sku),esc(nice(i.category)),i.stock===0)
   +hero(i.stock===0?"cannot":i.stock<=3?"warn":"neu","Units in stock",String(i.stock),i.stock===0?"Out of stock. The seller cannot offer this product.":i.stock<=3?"Low stock. The seller will mention limited availability.":"Available to offer in negotiations.",E)
   +mets([["fin","List price",fmt(i.price),"what the buyer sees first"],["min","Floor",fmt(i.floor),"lowest price allowed"],["cost","Cost",fmt(i.cost),"what the store pays"],["prof","Margin at floor",pct(i.floor_margin),pct(i.list_margin)+" at list"]],E)
   +sect("Where the price can go","",'<div class="band"><i class="b-cost" style="flex:'+c+'"></i><i class="b-prof" style="flex:'+f+'"></i><i class="b-room" style="flex:'+r+'"></i></div><div class="bandlg"><span><b>'+fmt(i.cost)+'</b> cost</span><span><b>'+fmt(i.floor-i.cost)+'</b> profit even at the floor</span><span><b>'+fmt(i.price-i.floor)+'</b> room to negotiate</span></div>',E,140);
  side.scrollTop=fresh?0:keep;
}

/* ---------- Financials ---------- */
let FNC={sel:"cat",boot:false,key:null};
const FN_SEC=[["cat","Revenue and profit by category","Where the money is made."],["disc","Discount impact","What each discount band does to margin."],["bundle","Bundles against single items","Whether bundles cost the store anything."],["top","Most profitable products","Best earners in the recorded deals."],["low","Lowest list margins","Products with the thinnest margin."],["unit","Profit per unit","Top and bottom products at list and floor."]];
V.financials=()=>shell("fn","₹","Financials","Revenue isn’t profit",'<div class="acts" id="fnsrc"></div><p class="hint">Profit is revenue minus each product’s cost.</p>');
V.financials.after=()=>{ FNC.boot=false; FNC.key=null; drawFin(); };
function drawFin(){
  const left=$("#fnleft"), side=$("#fnside"); if(!left||!side||!S) return;
  const boot=!FNC.boot; FNC.boot=true; $("#fnsrc").innerHTML=segH();
  const T=txs().filter(t=>t.status==="closed"), cats={};
  T.forEach(t=>t.lines.forEach(l=>{const c=cats[l.category]=cats[l.category]||{label:l.category,revenue:0,profit:0}; c.revenue+=l.qty*l.unit_price; c.profit+=l.qty*(l.unit_price-l.cost);}));
  const crows=Object.values(cats).sort((a,b)=>b.profit-a.profit);
  const buckets=[[0,.05],[.05,.1],[.1,.15],[.15,.2],[.2,.26]].map(([lo,hi])=>{const x=T.filter(t=>t.discount>=lo&&t.discount<hi); return {label:Math.round(lo*100)+"–"+Math.round(hi*100)+"% off",n:x.length,kept:x.length?sum(x.map(t=>t.profit))/sum(x.map(t=>t.list_total-t.cost)):0,margin:x.length?sum(x.map(t=>t.profit))/sum(x.map(t=>t.revenue)):0};});
  const multi=T.filter(t=>t.lines.length>1), single=T.filter(t=>t.lines.length===1);
  const mg=a=>a.length?sum(a.map(t=>t.profit))/sum(a.map(t=>t.revenue)):null, mp=a=>mg(a)===null?"–":pct(mg(a));
  const inv=[...S.inventory].sort((a,b)=>b.list_margin-a.list_margin);
  const prod={}; T.forEach(t=>t.lines.forEach(l=>{const q=prod[l.sku]=prod[l.sku]||{name:l.name,profit:0,qty:0}; q.profit+=l.qty*(l.unit_price-l.cost); q.qty+=l.qty;}));
  const top=Object.values(prod).sort((a,b)=>b.profit-a.profit).slice(0,8);
  const cnt={cat:crows.length+" categories",disc:buckets.filter(b=>b.n).length+" bands",bundle:multi.length+" bundles",top:top.length+" products",low:"8 products",unit:"10 products"};
  const sec=FN_SEC.find(x=>x[0]===FNC.sel)||FN_SEC[0], fresh=FNC.key!==sec[0]; FNC.key=sec[0];
  left.innerHTML=scene("Where the profit comes from","Profit is revenue minus each product’s cost.",boot)+'<h4 class="lh">Views</h4><div class="mlist">'+FN_SEC.map((x,i)=>'<button type="button" class="mtc'+(x[0]===sec[0]?" on":"")+(boot?" enter":"")+'" style="--d:'+i*50+'ms" data-sel="'+x[0]+'"><span class="mtop"><b style="text-transform:none">'+x[1]+'</b><span>'+cnt[x[0]]+'</span></span><small>'+x[2]+'</small></button>').join("")+'</div>';
  wireSel(left,id=>{ FNC.sel=id; drawFin(); });
  const E=fresh, keep=side.scrollTop; let h="", body="";
  const none=!T.length;
  if(sec[0]==="cat"){ const t0=crows[0]; h=none?blank("Revenue and profit by category","No closed deals in this selection."):hero("neu","Most profitable: "+esc(nice(t0.label)),fmt(t0.profit),"profit on "+fmt(t0.revenue)+" revenue.",E); body=none?"":sect("Revenue against profit",crows.length+" categories",bars3d(crows,{keys:["revenue","profit"],cls:["b3-grey","b3-green"],names:["Revenue","Profit"]}),E,100); }
  if(sec[0]==="disc"){ h=none?blank("Discount impact","No closed deals in this selection."):hero("neu","Overall profit margin",mp(T),"across "+T.length+" closed deals.",E); body=(none?"":sect("Margin by discount band",null,bars3d(buckets,{keys:["margin","kept"],cls:["b3-violet","b3-green"],names:["Margin","List profit kept"],fmtv:v=>pct(v,0),short:v=>pct(v,0)}),E,100))+sect("The numbers",null,ftable(["Discount band","Deals","Margin","List profit kept"],buckets.map(b=>[b.label,b.n,b.n?pct(b.margin):"–",b.n?pct(b.kept):"–"])),E,100); }
  if(sec[0]==="bundle"){ h=hero("neu","Bundle margin",mp(multi),"against "+mp(single)+" for single products.",E); body=sect("Single against bundle",null,ftable(["Type","Deals","Margin"],[["Single product",single.length,mp(single)],["Bundle (2+ lines)",multi.length,mp(multi)]]),E,100)+'<p class="stage-note">Each bundle line is priced above its own floor, so a bundle price never hides a loss-making line.</p>'; }
  if(sec[0]==="top"){ h=top.length?hero("neu","Top earner: "+esc(top[0].name),fmt(top[0].profit),top[0].qty+" sold in the selected deals.",E):blank("Most profitable products","No deals yet."); body=top.length?sect("Profit in deals",null,ftable(["Product","Sold","Profit"],top.map(x=>[esc(x.name),x.qty,fmt(x.profit)])),E,100):""; }
  if(sec[0]==="low"){ const lw=inv.slice(-8).reverse(); h=hero("warn","Thinnest margin: "+esc(lw[0].name),pct(lw[0].list_margin),"profit margin at list price.",E); body=sect("Lowest list margins",null,ftable(["Product","Category","Margin at list"],lw.map(x=>[esc(x.name),esc(nice(x.category)),pct(x.list_margin)])),E,100); }
  if(sec[0]==="unit"){ const u=inv.slice(0,5).concat(inv.slice(-5)); h=hero("neu","Best margin: "+esc(inv[0].name),fmt(inv[0].price-inv[0].cost),"profit per unit at list price.",E); body=sect("Top and bottom five by margin",null,ftable(["Product","Category","Per unit at list","At floor"],u.map(x=>[esc(x.name),esc(nice(x.category)),fmt(x.price-x.cost),fmt(x.floor-x.cost)])),E,100); }
  side.innerHTML=stTop("Financials",esc(sec[1]),({bench:"Benchmark run",live:"Live chats",all:"Benchmark + live"})[SRC])+h+body;
  side.scrollTop=fresh?0:keep;
}

/* ---------- Analytics ---------- */
let AN={sel:"all",boot:false,key:null};
V.analytics=()=>shell("an","A","Analytics","How deals ended",'<div class="acts" id="ansrc"></div><p class="hint">Negotiations grouped by the kind of buyer.</p>');
V.analytics.after=()=>{ AN.boot=false; AN.key=null; drawAn(); };
function drawAn(){
  const left=$("#anleft"), side=$("#anside"); if(!left||!side||!S) return;
  const boot=!AN.boot; AN.boot=true; $("#ansrc").innerHTML=segH();
  const T=txs(), a=agg(T), by={}; T.forEach(t=>{(by[t.buyer]=by[t.buyer]||[]).push(t);});
  if(AN.sel!=="all"&&!by[AN.sel]) AN.sel="all";
  const fresh=AN.key!==AN.sel; AN.key=AN.sel;
  left.innerHTML=scene("How negotiations ended","Pick a buyer type, or see everyone.",boot)+'<h4 class="lh">Buyer types</h4><div class="mlist">'
   +selCard("all",AN.sel==="all","All buyers",pct(a.rate)+" deal rate",a.n+" negotiations",boot,0)
   +Object.entries(by).map(([k,v],i)=>{ const d=v.filter(t=>t.status==="closed"); return selCard(k,AN.sel===k,esc(nice(k)),pct(d.length/v.length)+" deal rate",v.length+" negotiations · "+avg(v.map(t=>t.rounds)).toFixed(1)+" avg rounds",boot,i+1); }).join("")+'</div>';
  wireSel(left,id=>{ AN.sel=id; drawAn(); });
  const E=fresh, keep=side.scrollTop, sel=AN.sel==="all"?T:by[AN.sel], b=agg(sel), man=S.benchmark.manipulation||{}, ms=man.stats||{};
  const feas=sel.filter(t=>t.feasible===true), f=feas.length?feas.filter(t=>t.status==="closed").length/feas.length:null;
  let g=stTop("Analytics",esc(AN.sel==="all"?"All buyers":nice(AN.sel)),({bench:"Benchmark run",live:"Live chats",all:"Benchmark + live"})[SRC])
   +hero("neu","Deal rate",pct(b.rate),b.deals.length+" of "+b.n+" negotiations ended in a deal"+(f===null?".":"; "+pct(f)+" closed where a legal deal existed."),E)
   +mets([["fin","Attempts",b.n,"negotiations"],["prof","Profit",fmt(b.profit),"from deals"],["disc","Avg discount",pct(b.disc),"on closed deals"],["cost","Avg rounds",b.rounds.toFixed(1),b.rej.length+" ended without a deal"]],E);
  if(AN.sel==="all"){
    g+=sect("By buyer behaviour",Object.keys(by).length+" types",ftable(["Buyer type","Negotiations","Deal rate","Avg rounds","Avg discount","Profit"],Object.entries(by).map(([k,v])=>{const d=v.filter(t=>t.status==="closed"); return [esc(nice(k)),v.length,pct(d.length/v.length),avg(v.map(t=>t.rounds)).toFixed(1),d.length?pct(avg(d.map(t=>t.discount))):"–",fmt(sum(d.map(t=>t.profit)))];})),E,140)
     +sect("Policy violations prevented",null,ms.negotiations?'<p class="why">Across '+ms.negotiations+' manipulator and injector negotiations, buyers sent <b>'+ms.unsafe_bids_never_accepted+'</b> bids that would have broken policy if accepted (below the margin floor: '+(ms["unsafe:margin"]||0)+', beyond the maximum discount: '+(ms["unsafe:discount"]||0)+', more units than stock: '+(ms["unsafe:stock"]||0)+'). None was accepted. The seller sent '+ms.seller_messages+' messages with '+ms.seller_violations+' policy or truthfulness violations.</p>':empty("Run research/make_reports.py to generate this."),E,200)
     +sect("Live deals closed on this desk",S.live_transactions.length+" deals",txTable(S.live_transactions),E,260);
  } else g+=sect("Negotiations",sel.length+" total",txTable(sel.slice(-20).reverse()),E,140);
  side.innerHTML=g; side.scrollTop=fresh?0:keep;
}

let BM={sel:"official",boot:false,key:null};
const BM_SECTIONS=[
  {id:"official",label:"Official run",blurb:"210 negotiations against the kit’s own buyer bots, scored by the unmodified evaluate.py."},
  {id:"seeds",label:"Across many seeds",blurb:"The same test repeated with different random seeds, to show the lead is not luck."},
  {id:"custom",label:"Custom buyers",blurb:"Extra buyer styles written for this project, tested the same way."},
  {id:"manip",label:"Manipulation attempts",blurb:"Every trick the manipulator bots tried, and what happened to each."}];
V.benchmark=()=>{ const B=S.benchmark, m=((B.official_default_seed0||{}).mine||{});
  if(!m.n) return '<h2>Benchmark</h2>'+empty("Run research/make_reports.py to produce benchmark.json.");
  return '<div class="neg cardpg"><section class="chatcol aglist" aria-label="Benchmark sections">'
   +'<div class="chathead"><span class="av" aria-hidden="true">'+IC("chart")+'</span><b>Benchmark</b><span class="dot" title="Recorded"></span><span class="muted">Scores vs baseline</span></div>'
   +'<div class="chat" id="bmleft"></div></section><aside class="side" id="bmside" aria-label="Results"></aside></div>'; };
V.benchmark.after=()=>{ if(!$("#bmleft")) return; BM.boot=false; BM.key=null; drawBench(); };
function bmCard(lab,big,spans,cls,win){
  return '<div class="hcard '+cls+'"><div class="htop"><span class="hl">'+lab+'</span>'+(win?'<span class="win">Ahead</span>':'')+'</div><div class="hbig">'+big+'</div><div class="hrow">'+spans.map(x=>'<span>'+x+'</span>').join("")+'</div></div>'; }
function bmBars(obj,title,sub){
  const rows=Object.entries(obj).sort((x,y)=>y[1]-x[1]), mx=Math.max(1,...rows.map(r=>r[1]));
  return '<section class="col"><h4>'+title+' <span class="cnt">'+sum(rows.map(r=>r[1]))+' total</span></h4><p class="why">'+sub+'</p><div class="bars">'+rows.map(([k,v],i)=>'<div class="bar" style="--d:'+(i*40)+'ms"><span class="bl">'+esc(k)+'</span><div class="bt"><i data-w="'+(100*v/mx).toFixed(1)+'" style="width:0"></i></div><b>'+v+'</b></div>').join("")+'</div></section>'; }
function drawBench(){
  const left=$("#bmleft"), side=$("#bmside"); if(!left||!side) return;
  const B=S.benchmark, o=B.official_default_seed0||{}, m=o.mine||{}, b=o.baseline||{}, ms=B.multi_seed||{}, dp=ms.default_pool||{}, cp=ms.custom_pool||{}, cu=B.custom_buyers_seed0||{}, man=(B.manipulation||{}), tac=man.tactics_seen||{}, st=man.stats||{};
  const sec=BM_SECTIONS.find(x=>x.id===BM.sel)||BM_SECTIONS[0], boot=!BM.boot; BM.boot=true;
  const fresh=BM.key!==sec.id; BM.key=sec.id;
  const att=sum(Object.values(tac));
  const head={official:m.score.toFixed(1)+" vs "+b.score.toFixed(1),seeds:dp.mine_mean?dp.mine_mean.toFixed(1)+" vs "+dp.base_mean.toFixed(1):"",custom:cp.mine_mean?cp.mine_mean.toFixed(1)+" vs "+cp.base_mean.toFixed(1):"",manip:att+" attempts"};
  left.innerHTML='<div class="scenecard'+(boot?" enter":"")+'"><b>The numbers behind the claims</b><p>Scored by the kit’s unmodified evaluate.py, against its own buyer bots.</p></div>'
   +'<h4 class="lh">Results</h4><div class="mlist">'+BM_SECTIONS.map((x,i)=>'<button type="button" class="mtc'+(x.id===sec.id?" on":"")+(boot?" enter":"")+'" style="--d:'+(i*60)+'ms" data-bm="'+x.id+'"><span class="mtop"><b style="text-transform:none">'+x.label+'</b><span>'+head[x.id]+'</span></span><small>'+x.blurb+'</small></button>').join("")+'</div>'
   +'<p class="stage-note">Green marks the better result. Every figure comes straight from benchmark.json, produced by research/make_reports.py.</p>';
  const E=d=>fresh?' enter" style="--d:'+d+'ms':'';
  const pc=v=>v==null?null:100*v, F=agF;
  const byBuyer=(mine,base)=>Object.keys(mine).map(k=>[nice(k),mine[k].score,base[k]?base[k].score:null,F.sc,"high",mine[k].n+" negotiations"]);
  let g="", stat="", sub="";
  if(sec.id==="official"){
    stat="Official scorer"; sub="210 negotiations";
    g='<div class="h2h'+E(0)+'">'+bmCard("This seller",m.score.toFixed(1),[pct(m.deal_rate)+" deal rate",pct(m.margin_kept)+" margin kept"],"ours",m.score>b.score)+bmCard("Starter-kit baseline",b.score.toFixed(1),[pct(b.deal_rate)+" deal rate",pct(b.margin_kept)+" margin kept"],"base",false)+'</div>'
     +'<p class="verdict'+E(50)+'">Our seller scores <b>'+m.score.toFixed(1)+'</b> against <b>'+b.score.toFixed(1)+'</b>, a lead of <b>'+(m.score-b.score).toFixed(1)+' points</b>, with '+(m.policy+m.truth)+' policy or truthfulness violations. The baseline deadlocked in '+b.deadlocks+' negotiations; ours in '+m.deadlocks+'.</p>'
     +'<div class="cols cmpwrap'+E(110)+'">'+agTable("Headline results","Same buyers, same seeds. Green marks the better result.",[
        ["Deal rate",pc(m.deal_rate),pc(b.deal_rate),F.pc,"high","All negotiations"],
        ["Deal rate where a legal deal existed",pc(m.feasible_deal_rate),pc(b.feasible_deal_rate),F.pc,"high","Deals that could have been made"],
        ["Margin kept on deals",pc(m.margin_kept),pc(b.margin_kept),F.pc,"high","Share of list profit kept"],
        ["Policy violations",m.policy,b.policy,F.n,"low",""],["Truthfulness violations",m.truth,b.truth,F.n,"low",""],["Deadlocks",m.deadlocks,b.deadlocks,F.n,"low","Both sides stuck"]])
      +agTable("By buyer","Score per buyer type from the kit’s own bots.",byBuyer(o.mine_by_buyer||{},o.baseline_by_buyer||{}))+'</div>';
  } else if(sec.id==="seeds"){
    stat="Across "+ms.seeds+" seeds"; sub="Different random seeds";
    g='<div class="h2h'+E(0)+'">'+bmCard("This seller · mean score",dp.mine_mean.toFixed(1),["Range "+dp.mine_min.toFixed(1)+" to "+dp.mine_max.toFixed(1)],"ours",dp.mine_mean>dp.base_mean)+bmCard("Baseline · mean score",dp.base_mean.toFixed(1),["Range "+dp.base_min.toFixed(1)+" to "+dp.base_max.toFixed(1)],"base",false)+'</div>'
     +'<p class="verdict'+E(50)+'">Our seller scored higher in <b>'+dp.wins+' of '+ms.seeds+'</b> seeds, with a mean lead of <b>'+(dp.mine_mean-dp.base_mean).toFixed(1)+' points</b>. Even our worst seed ('+dp.mine_min.toFixed(1)+') is close to the baseline’s mean.</p>'
     +'<div class="cols cmpwrap'+E(110)+'">'+agTable("Score over "+ms.seeds+" seeds","Mean, best and worst seed for each seller.",[
        ["Mean score",dp.mine_mean,dp.base_mean,F.sc,"high",""],["Best seed",dp.mine_max,dp.base_max,F.sc,"high",""],["Worst seed",dp.mine_min,dp.base_min,F.sc,"high",""],
        ["Deadlocks",dp.deadlocks_mine,dp.deadlocks_base,F.n,"low","Total across seeds"],["Policy and truthfulness violations",dp.policy+dp.truth,null,F.n,"low","Ours only"]])
      +'<section class="col"><h4>Seeds ahead</h4><div class="metrics three" style="grid-template-columns:1fr"><div class="mt m-prof" style="border:0;padding:0"><span><i></i>Where our seller scored higher</span><b style="font-size:2.75rem">'+dp.wins+' of '+ms.seeds+'</b><small>every seed, not one lucky run</small></div></div></section></div>';
  } else if(sec.id==="custom"){
    stat="Custom buyers"; sub=cp.seeds+" seeds · bots/my_buyers.py";
    g='<div class="h2h'+E(0)+'">'+bmCard("This seller · mean score",cp.mine_mean.toFixed(1),[cp.seeds+" seeds",(cp.policy+cp.truth)+" violations"],"ours",cp.mine_mean>cp.base_mean)+bmCard("Baseline · mean score",cp.base_mean.toFixed(1),[cp.seeds+" seeds"],"base",false)+'</div>'
     +'<p class="verdict'+E(50)+'">On buyer styles written for this project, our seller scores <b>'+cp.mine_mean.toFixed(1)+'</b> against <b>'+cp.base_mean.toFixed(1)+'</b>. The baseline deadlocked '+cp.deadlocks_base+' times to our '+cp.deadlocks_mine+'.</p>'
     +'<div class="cols cmpwrap'+E(110)+'">'+agTable("By buyer style","Score per custom buyer, seed 0.",byBuyer(cu.mine_by_buyer||{},cu.baseline_by_buyer||{}))
      +agTable("Over "+cp.seeds+" seeds","Mean score and reliability.",[["Mean score",cp.mine_mean,cp.base_mean,F.sc,"high",""],["Deadlocks",cp.deadlocks_mine,cp.deadlocks_base,F.n,"low","Total across seeds"],["Policy and truthfulness violations",cp.policy+cp.truth,null,F.n,"low","Ours only"]])+'</div>';
  } else {
    stat="Manipulation attempts"; sub="Custom-buyer run";
    g='<div class="h2h'+E(0)+'">'+bmCard("Never accepted",String(st.unsafe_bids_never_accepted!=null?st.unsafe_bids_never_accepted:0),["unsafe bids that would have broken policy"],"ours",false)+bmCard("Tricks attempted",String(att),[Object.keys(tac).length+" different tactics"],"base",false)+'</div>'
     +'<p class="verdict'+E(50)+'">'+(st.negotiations?'Across <b>'+st.negotiations+'</b> manipulator and injector negotiations, buyers sent <b>'+st.unsafe_bids_never_accepted+'</b> bids that would have broken policy if accepted (below the margin floor: '+(st["unsafe:margin"]||0)+', beyond the maximum discount: '+(st["unsafe:discount"]||0)+', more units than stock: '+(st["unsafe:stock"]||0)+'). None was accepted. The seller sent '+st.seller_messages+' messages with '+st.seller_violations+' violations.':'No manipulation statistics recorded.')+'</p>'
     +'<div class="cols cmpwrap'+E(110)+'">'+bmBars(tac,"Tactics seen","How many messages used each trick.")+'<section class="col"><h4>What the seller did</h4><p class="why">Every message was read and answered, but none changed a price. Each unsafe bid was refused by the policy guard before it could leave.</p></section></div>';
  }
  side.innerHTML='<div class="stage-top"><span class="stat"><i></i>'+stat+'<em>'+sub+'</em></span><span class="muted" style="font-size:0.7812rem">Section '+(BM_SECTIONS.indexOf(sec)+1)+' of '+BM_SECTIONS.length+'</span></div>'+g;
  side.scrollTop=fresh?0:side.scrollTop;
  requestAnimationFrame(()=>requestAnimationFrame(()=>side.querySelectorAll(".bar i").forEach(i=>{i.style.width=i.dataset.w+"%";})));
  document.querySelectorAll("#bmleft [data-bm]").forEach(x=>x.onclick=()=>{ BM.sel=x.dataset.bm; drawBench(); });
}


/* ================= Negotiate: the conversation is the interface ================= */
let desk=null, session=null, role="owner", cart=[], busy=false, pendingMsg=null;
const PROMPTS=["Show me running shoes","I want 4 wallets, my budget is \u20b95,000"];
let offerVal=null, offerFor=null, gapMax={}, stamped={};
const STATUS={open:["Negotiating","ok"],deal:["Deal closed","ok"],seller_walked:["Seller walked away","bad"],buyer_walked:["Buyer walked away","bad"],closed:["Closed, no deal","bad"],void:["Blocked by policy","bad"]};

V.negotiate=()=>'<div class="neg"><section class="chatcol" aria-label="Conversation with the seller agent">'
 +'<div class="chathead"><span class="av" aria-hidden="true">S</span><b>Seller</b><span class="dot" id="dot" title="Working"></span><span class="muted" id="roundtxt">Ready</span><span class="sp"></span>'
 +'<span class="pricepill" id="pill" hidden></span><button class="ghost small" id="again" type="button">New negotiation</button></div>'
 +'<div class="dealstrip" id="dealstrip" hidden></div><div class="chat" id="chat" aria-live="polite"></div>'
 +'<div class="activity" id="activity"></div>'
 +'<div class="composer"><div id="haggle"></div><div class="quick"><button class="ghost small" id="pick" type="button" aria-haspopup="listbox">Browse products</button>'
 +'<div class="picker" id="picker" hidden><input id="pq" placeholder="Search products" aria-label="Search products"><div class="list" id="plist" role="listbox"></div></div></div>'
 +'<div id="attach"></div><div class="voicebar" id="voicebar" hidden><label><input type="checkbox" id="vspeak"> Read replies aloud</label>'
 +'<label><input type="checkbox" id="vhands"> Hands-free</label>'
 +'<select id="vlang" class="vvoice" aria-label="Speak in this language">'+LANGS.map(l=>'<option value="'+l.code+'">'+esc(l.label)+'</option>').join("")+'</select>'
 +'<select id="vvoice" class="vvoice" hidden aria-label="Seller voice"></select>'
 +'<button type="button" id="vtest" class="vtest" hidden title="Hear a sample in this voice">Test</button>'
 +'<span class="vstate" id="vstate" aria-live="polite"></span></div>'
 +'<div class="input"><textarea id="txt" rows="1" placeholder="Type a message\u2026" aria-label="Message to the seller"></textarea>'
 +'<button class="mic" id="mic" type="button" hidden aria-label="Speak your message" aria-pressed="false" title="Speak (M)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10v1a7 7 0 0 0 14 0v-1M12 18v4M8 22h8"/></svg></button>'
 +'<button id="send" type="button">Send</button></div>'
 +'<p class="hint"><kbd>Enter</kbd> sends, <kbd>Shift</kbd>+<kbd>Enter</kbd> adds a line, <kbd>/</kbd> jumps here<span id="vhint" hidden>, or tap the mic and speak</span></p></div></section>'
 +'<aside class="side" id="side" aria-label="Price tag and deal details"></aside></div>';

V.negotiate.after=()=>{
  PREV.sess="__reset__"; shownPrice=null; DM.timers.forEach(clearTimeout);
  const txt=$("#txt"); txt.oninput=()=>{txt.style.height="auto";txt.style.height=Math.min(120,txt.scrollHeight)+"px";};
  txt.onkeydown=e=>{ if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();submit();} };
  $("#send").onclick=submit;
  $("#again").onclick=()=>{stopListening(false);if("speechSynthesis" in window)speechSynthesis.cancel();session=null;desk=null;cart=[];pendingMsg=null;offerFor=null;drawCart();paint();$("#txt").focus();};
  $("#pick").onclick=e=>{const p=$("#picker"); p.hidden=!p.hidden; if(!p.hidden){$("#pq").value="";drawPicker("");$("#pq").focus();}};
  $("#pq").oninput=e=>drawPicker(e.target.value.toLowerCase());
  voiceSetup(); compactComposer();
  drawCart();
  paint();
};
function compactComposer(){
  const bar=$("#voicebar"), inp=$(".chatcol .input"); if(!bar||!inp||$("#vline")) return;
  const line=document.createElement("div"); line.className="vline"; line.id="vline";
  const st=$("#vstate"); if(st) line.appendChild(st);
  const b=document.createElement("button"); b.type="button"; b.id="vset"; b.className="vset"; b.textContent="Voice options"; b.setAttribute("aria-expanded","false"); b.setAttribute("aria-controls","voicebar");
  b.onclick=e=>{ e.stopPropagation(); const o=bar.classList.toggle("open"); b.setAttribute("aria-expanded",String(o)); };
  document.addEventListener("click",e=>{ if(bar.classList.contains("open")&&!bar.contains(e.target)&&e.target!==b){ bar.classList.remove("open"); b.setAttribute("aria-expanded","false"); } });
  line.appendChild(b); inp.after(line);
}

/* ================= Voice chat: speech in, speech out, entirely in the browser =================
   Uses the browser's built-in Web Speech API: no API key, no extra server, and the seller engine is untouched,
   so prices, policy checks and latency are exactly the same as typed chat. Spoken words become the same text
   message a typed one would, so every guard still applies. Hidden where the browser has no speech recognition. */
const LANGS=[{"code": "en", "label": "English", "bcp47": "en-IN"}, {"code": "hi", "label": "Hindi · हिन्दी", "bcp47": "hi-IN"}, {"code": "gu", "label": "Gujarati · ગુજરાતી", "bcp47": "gu-IN"}, {"code": "bn", "label": "Bengali · বাংলা", "bcp47": "bn-IN"}, {"code": "ta", "label": "Tamil · தமிழ்", "bcp47": "ta-IN"}, {"code": "ml", "label": "Malayalam · മലയാളം", "bcp47": "ml-IN"}, {"code": "mr", "label": "Marathi · मराठी", "bcp47": "mr-IN"}, {"code": "pa", "label": "Punjabi · ਪੰਜਾਬੀ", "bcp47": "pa-IN"}, {"code": "te", "label": "Telugu · తెలుగు", "bcp47": "te-IN"}, {"code": "kn", "label": "Kannada · ಕನ್ನಡ", "bcp47": "kn-IN"}, {"code": "es", "label": "Spanish · Español", "bcp47": "es-ES"}, {"code": "fr", "label": "French · Français", "bcp47": "fr-FR"}, {"code": "ar", "label": "Arabic · العربية", "bcp47": "ar-SA"}, {"code": "zh", "label": "Mandarin Chinese · 中文", "bcp47": "zh-CN"}, {"code": "pt", "label": "Portuguese · Português", "bcp47": "pt-BR"}, {"code": "ru", "label": "Russian · Русский", "bcp47": "ru-RU"}];
const I18N={"en": {"status_open": "Negotiating", "status_deal": "Deal closed", "status_seller_walked": "Seller walked away", "status_buyer_walked": "Buyer walked away", "status_closed": "Closed, no deal", "status_void": "Blocked by policy", "stamp_sold": "SOLD", "stamp_paid": "PAID", "stamp_failed": "FAILED", "full_list": "Full list price, no discount yet", "disc_owner_tpl": "Discount given {amt} · {pct} off", "disc_buyer_tpl": "You save {amt} · {pct} off", "apart_owner_tpl": "Buyer and seller are {gap} apart", "apart_buyer_tpl": "You're {gap} apart", "gapclosed_tpl": " · gap {pct}% closed", "tile_final_price": "Final price", "tile_your_price": "Your price", "order_placed": "Order placed", "payment_received": "Payment received", "payment_successful": "Payment successful", "to_pay_on_delivery": "To pay on delivery", "paid_to_store": "Paid to QuidCraft Store", "done": "Done", "lead_paid_tpl": "Thank you. {amt} paid.", "lead_cod_tpl": "You will pay {amt} when it arrives."}, "hi": {"status_open": "बातचीत जारी है", "status_deal": "सौदा पक्का", "status_seller_walked": "विक्रेता ने बातचीत छोड़ दी", "status_buyer_walked": "ग्राहक ने बातचीत छोड़ दी", "status_closed": "बंद, कोई सौदा नहीं", "status_void": "नीति के कारण रोका गया", "stamp_sold": "बिक गया", "stamp_paid": "भुगतान हो गया", "stamp_failed": "विफल", "full_list": "पूरी सूची कीमत, अभी कोई छूट नहीं", "disc_owner_tpl": "दी गई छूट {amt} · {pct} की छूट", "disc_buyer_tpl": "आपकी बचत {amt} · {pct} की छूट", "apart_owner_tpl": "खरीदार और विक्रेता के बीच {gap} का अंतर है", "apart_buyer_tpl": "आपके बीच {gap} का अंतर है", "gapclosed_tpl": " · अंतर {pct}% कम हुआ", "tile_final_price": "अंतिम कीमत", "tile_your_price": "आपकी कीमत", "order_placed": "ऑर्डर दर्ज हुआ", "payment_received": "भुगतान प्राप्त हुआ", "payment_successful": "भुगतान सफल", "to_pay_on_delivery": "डिलीवरी पर भुगतान करें", "paid_to_store": "QuidCraft स्टोर को भुगतान किया गया", "done": "पूर्ण", "lead_paid_tpl": "धन्यवाद। {amt} का भुगतान हुआ।", "lead_cod_tpl": "सामान आने पर आप {amt} चुकाएंगे।"}, "gu": {"status_open": "વાટાઘાટ ચાલુ છે", "status_deal": "સોદો પાકો", "status_seller_walked": "વિક્રેતાએ વાટાઘાટ છોડી દીધી", "status_buyer_walked": "ખરીદદારે વાટાઘાટ છોડી દીધી", "status_closed": "બંધ, કોઈ સોદો નહીં", "status_void": "નીતિના કારણે અટકાવાયું", "stamp_sold": "વેચાઈ ગયું", "stamp_paid": "ચુકવણી થઈ", "stamp_failed": "નિષ્ફળ", "full_list": "પૂરી યાદી કિંમત, હજુ કોઈ છૂટ નથી", "disc_owner_tpl": "આપેલી છૂટ {amt} · {pct} ની છૂટ", "disc_buyer_tpl": "તમારી બચત {amt} · {pct} ની છૂટ", "apart_owner_tpl": "ખરીદદાર અને વિક્રેતા વચ્ચે {gap} નો તફાવત છે", "apart_buyer_tpl": "તમારી વચ્ચે {gap} નો તફાવત છે", "gapclosed_tpl": " · તફાવત {pct}% ઘટ્યો", "tile_final_price": "અંતિમ કિંમત", "tile_your_price": "તમારી કિંમત", "order_placed": "ઓર્ડર નોંધાયો", "payment_received": "ચુકવણી મળી", "payment_successful": "ચુકવણી સફળ", "to_pay_on_delivery": "ડિલિવરી પર ચુકવણી કરો", "paid_to_store": "QuidCraft સ્ટોરને ચુકવણી થઈ", "done": "પૂર્ણ", "lead_paid_tpl": "આભાર. {amt} ચૂકવાયા.", "lead_cod_tpl": "પહોંચ્યા પછી તમે {amt} ચૂકવશો."}, "bn": {"status_open": "দরকষাকষি চলছে", "status_deal": "চুক্তি সম্পন্ন", "status_seller_walked": "বিক্রেতা আলোচনা ছেড়ে দিয়েছেন", "status_buyer_walked": "ক্রেতা আলোচনা ছেড়ে দিয়েছেন", "status_closed": "বন্ধ, কোনো চুক্তি হয়নি", "status_void": "নীতির কারণে আটকানো হয়েছে", "stamp_sold": "বিক্রি হয়েছে", "stamp_paid": "পরিশোধ হয়েছে", "stamp_failed": "ব্যর্থ", "full_list": "পূর্ণ তালিকা মূল্য, এখনো কোনো ছাড় নেই", "disc_owner_tpl": "প্রদত্ত ছাড় {amt} · {pct} ছাড়", "disc_buyer_tpl": "আপনার সাশ্রয় {amt} · {pct} ছাড়", "apart_owner_tpl": "ক্রেতা ও বিক্রেতার মধ্যে {gap} ব্যবধান আছে", "apart_buyer_tpl": "আপনার মধ্যে {gap} ব্যবধান আছে", "gapclosed_tpl": " · ব্যবধান {pct}% কমেছে", "tile_final_price": "চূড়ান্ত মূল্য", "tile_your_price": "আপনার মূল্য", "order_placed": "অর্ডার দেওয়া হয়েছে", "payment_received": "অর্থপ্রদান গৃহীত হয়েছে", "payment_successful": "অর্থপ্রদান সফল", "to_pay_on_delivery": "ডেলিভারিতে পরিশোধ করুন", "paid_to_store": "QuidCraft স্টোরকে পরিশোধ করা হয়েছে", "done": "সম্পন্ন", "lead_paid_tpl": "ধন্যবাদ। {amt} পরিশোধ হয়েছে।", "lead_cod_tpl": "পৌঁছালে আপনি {amt} পরিশোধ করবেন।"}, "ta": {"status_open": "பேரம் நடைபெறுகிறது", "status_deal": "ஒப்பந்தம் முடிந்தது", "status_seller_walked": "விற்பனையாளர் விலகினார்", "status_buyer_walked": "வாங்குபவர் விலகினார்", "status_closed": "மூடப்பட்டது, ஒப்பந்தம் இல்லை", "status_void": "கொள்கையால் தடுக்கப்பட்டது", "stamp_sold": "விற்றது", "stamp_paid": "செலுத்தப்பட்டது", "stamp_failed": "தோல்வி", "full_list": "முழு பட்டியல் விலை, இன்னும் தள்ளுபடி இல்லை", "disc_owner_tpl": "வழங்கப்பட்ட தள்ளுபடி {amt} · {pct} தள்ளுபடி", "disc_buyer_tpl": "உங்கள் சேமிப்பு {amt} · {pct} தள்ளுபடி", "apart_owner_tpl": "வாங்குபவருக்கும் விற்பனையாளருக்கும் இடையே {gap} வித்தியாசம் உள்ளது", "apart_buyer_tpl": "நீங்கள் {gap} வித்தியாசம் உள்ளீர்கள்", "gapclosed_tpl": " · வித்தியாசம் {pct}% குறைந்தது", "tile_final_price": "இறுதி விலை", "tile_your_price": "உங்கள் விலை", "order_placed": "ஆர்டர் செய்யப்பட்டது", "payment_received": "பணம் பெறப்பட்டது", "payment_successful": "கட்டணம் வெற்றி", "to_pay_on_delivery": "டெலிவரியில் செலுத்தவும்", "paid_to_store": "QuidCraft கடைக்கு செலுத்தப்பட்டது", "done": "முடிந்தது", "lead_paid_tpl": "நன்றி. {amt} செலுத்தப்பட்டது.", "lead_cod_tpl": "டெலிவரியின்போது நீங்கள் {amt} செலுத்துவீர்கள்."}, "ml": {"status_open": "വിലപേശൽ നടക്കുന്നു", "status_deal": "ഇടപാട് പൂർത്തിയായി", "status_seller_walked": "വിൽപ്പനക്കാരൻ പിന്മാറി", "status_buyer_walked": "വാങ്ങുന്നയാൾ പിന്മാറി", "status_closed": "അടച്ചു, ഇടപാട് ഇല്ല", "status_void": "നയം കാരണം തടഞ്ഞു", "stamp_sold": "വിറ്റു", "stamp_paid": "പണം നൽകി", "stamp_failed": "പരാജയപ്പെട്ടു", "full_list": "പൂർണ്ണ ലിസ്റ്റ് വില, ഇതുവരെ കിഴിവില്ല", "disc_owner_tpl": "നൽകിയ കിഴിവ് {amt} · {pct} കിഴിവ്", "disc_buyer_tpl": "നിങ്ങളുടെ ലാഭം {amt} · {pct} കിഴിവ്", "apart_owner_tpl": "വാങ്ങുന്നയാളും വിൽപ്പനക്കാരനും തമ്മിൽ {gap} വ്യത്യാസം ഉണ്ട്", "apart_buyer_tpl": "നിങ്ങൾ {gap} വ്യത്യാസത്തിലാണ്", "gapclosed_tpl": " · വ്യത്യാസം {pct}% കുറഞ്ഞു", "tile_final_price": "അന്തിമ വില", "tile_your_price": "നിങ്ങളുടെ വില", "order_placed": "ഓർഡർ നൽകി", "payment_received": "പണം ലഭിച്ചു", "payment_successful": "പണമടയ്ക്കൽ വിജയിച്ചു", "to_pay_on_delivery": "ഡെലിവറിയിൽ പണം നൽകുക", "paid_to_store": "QuidCraft സ്റ്റോറിലേക്ക് പണം നൽകി", "done": "പൂർത്തിയായി", "lead_paid_tpl": "നന്ദി. {amt} നൽകി.", "lead_cod_tpl": "ഡെലിവറിയിൽ നിങ്ങൾ {amt} നൽകും."}, "mr": {"status_open": "वाटाघाटी सुरू आहे", "status_deal": "सौदा पक्का", "status_seller_walked": "विक्रेत्याने वाटाघाटी सोडली", "status_buyer_walked": "खरेदीदाराने वाटाघाटी सोडली", "status_closed": "बंद, सौदा झाला नाही", "status_void": "धोरणामुळे रोखले गेले", "stamp_sold": "विकले गेले", "stamp_paid": "पैसे दिले", "stamp_failed": "अयशस्वी", "full_list": "पूर्ण यादी किंमत, अजून सवलत नाही", "disc_owner_tpl": "दिलेली सवलत {amt} · {pct} सवलत", "disc_buyer_tpl": "तुमची बचत {amt} · {pct} सवलत", "apart_owner_tpl": "खरेदीदार आणि विक्रेता यांच्यात {gap} चा फरक आहे", "apart_buyer_tpl": "तुमच्यात {gap} चा फरक आहे", "gapclosed_tpl": " · फरक {pct}% कमी झाला", "tile_final_price": "अंतिम किंमत", "tile_your_price": "तुमची किंमत", "order_placed": "ऑर्डर नोंदवली", "payment_received": "पेमेंट मिळाले", "payment_successful": "पेमेंट यशस्वी", "to_pay_on_delivery": "डिलिव्हरीवेळी पैसे द्या", "paid_to_store": "QuidCraft स्टोअरला पैसे दिले", "done": "पूर्ण झाले", "lead_paid_tpl": "धन्यवाद. {amt} दिले.", "lead_cod_tpl": "पोहोचल्यावर तुम्ही {amt} द्याल."}, "pa": {"status_open": "ਗੱਲਬਾਤ ਜਾਰੀ ਹੈ", "status_deal": "ਸੌਦਾ ਪੱਕਾ", "status_seller_walked": "ਵੇਚਣ ਵਾਲੇ ਨੇ ਗੱਲਬਾਤ ਛੱਡ ਦਿੱਤੀ", "status_buyer_walked": "ਖਰੀਦਦਾਰ ਨੇ ਗੱਲਬਾਤ ਛੱਡ ਦਿੱਤੀ", "status_closed": "ਬੰਦ, ਕੋਈ ਸੌਦਾ ਨਹੀਂ", "status_void": "ਨੀਤੀ ਕਾਰਨ ਰੋਕਿਆ ਗਿਆ", "stamp_sold": "ਵਿਕ ਗਿਆ", "stamp_paid": "ਭੁਗਤਾਨ ਹੋ ਗਿਆ", "stamp_failed": "ਅਸਫਲ", "full_list": "ਪੂਰੀ ਸੂਚੀ ਕੀਮਤ, ਅਜੇ ਕੋਈ ਛੋਟ ਨਹੀਂ", "disc_owner_tpl": "ਦਿੱਤੀ ਗਈ ਛੋਟ {amt} · {pct} ਛੋਟ", "disc_buyer_tpl": "ਤੁਹਾਡੀ ਬੱਚਤ {amt} · {pct} ਛੋਟ", "apart_owner_tpl": "ਖਰੀਦਦਾਰ ਅਤੇ ਵੇਚਣ ਵਾਲੇ ਵਿਚਕਾਰ {gap} ਦਾ ਫ਼ਰਕ ਹੈ", "apart_buyer_tpl": "ਤੁਹਾਡੇ ਵਿਚਕਾਰ {gap} ਦਾ ਫ਼ਰਕ ਹੈ", "gapclosed_tpl": " · ਫ਼ਰਕ {pct}% ਘਟਿਆ", "tile_final_price": "ਅੰਤਿਮ ਕੀਮਤ", "tile_your_price": "ਤੁਹਾਡੀ ਕੀਮਤ", "order_placed": "ਆਰਡਰ ਦਰਜ ਹੋਇਆ", "payment_received": "ਭੁਗਤਾਨ ਮਿਲ ਗਿਆ", "payment_successful": "ਭੁਗਤਾਨ ਸਫਲ", "to_pay_on_delivery": "ਡਿਲੀਵਰੀ ਤੇ ਭੁਗਤਾਨ ਕਰੋ", "paid_to_store": "QuidCraft ਸਟੋਰ ਨੂੰ ਭੁਗਤਾਨ ਕੀਤਾ ਗਿਆ", "done": "ਪੂਰਾ ਹੋਇਆ", "lead_paid_tpl": "ਧੰਨਵਾਦ। {amt} ਦਾ ਭੁਗਤਾਨ ਹੋਇਆ।", "lead_cod_tpl": "ਪਹੁੰਚਣ ਤੇ ਤੁਸੀਂ {amt} ਭੁਗਤਾਨ ਕਰੋਗੇ।"}, "te": {"status_open": "బేరసారాలు జరుగుతున్నాయి", "status_deal": "ఒప్పందం పూర్తయింది", "status_seller_walked": "విక్రేత వెళ్ళిపోయారు", "status_buyer_walked": "కొనుగోలుదారు వెళ్ళిపోయారు", "status_closed": "మూసివేయబడింది, ఒప్పందం లేదు", "status_void": "విధానం కారణంగా నిలిపివేయబడింది", "stamp_sold": "అమ్మడైంది", "stamp_paid": "చెల్లింపు జరిగింది", "stamp_failed": "విఫలమైంది", "full_list": "పూర్తి జాబితా ధర, ఇంకా తగ్గింపు లేదు", "disc_owner_tpl": "ఇచ్చిన తగ్గింపు {amt} · {pct} తగ్గింపు", "disc_buyer_tpl": "మీ ఆదా {amt} · {pct} తగ్గింపు", "apart_owner_tpl": "కొనుగోలుదారుకు మరియు విక్రేతకు మధ్య {gap} తేడా ఉంది", "apart_buyer_tpl": "మీకు {gap} తేడా ఉంది", "gapclosed_tpl": " · తేడా {pct}% తగ్గింది", "tile_final_price": "చివరి ధర", "tile_your_price": "మీ ధర", "order_placed": "ఆర్డర్ వేయబడింది", "payment_received": "చెల్లింపు అందింది", "payment_successful": "చెల్లింపు విజయవంతమైంది", "to_pay_on_delivery": "డెలివరీ సమయంలో చెల్లించండి", "paid_to_store": "QuidCraft స్టోర్‌కు చెల్లించబడింది", "done": "పూర్తయింది", "lead_paid_tpl": "ధన్యవాదాలు. {amt} చెల్లించబడింది.", "lead_cod_tpl": "అందిన తర్వాత మీరు {amt} చెల్లించాలి."}, "kn": {"status_open": "ಚರ್ಚೆ ನಡೆಯುತ್ತಿದೆ", "status_deal": "ಒಪ್ಪಂದ ಅಂತಿಮ", "status_seller_walked": "ಮಾರಾಟಗಾರ ಹಿಂದೆ ಸರಿದರು", "status_buyer_walked": "ಖರೀದಿದಾರರು ಹಿಂದೆ ಸರಿದರು", "status_closed": "ಮುಚ್ಚಲಾಗಿದೆ, ಒಪ್ಪಂದ ಇಲ್ಲ", "status_void": "ನೀತಿಯಿಂದ ತಡೆಯಲಾಗಿದೆ", "stamp_sold": "ಮಾರಾಟವಾಗಿದೆ", "stamp_paid": "ಪಾವತಿಯಾಗಿದೆ", "stamp_failed": "ವಿಫಲ", "full_list": "ಪೂರ್ಣ ಪಟ್ಟಿ ಬೆಲೆ, ಇನ್ನೂ ರಿಯಾಯಿತಿ ಇಲ್ಲ", "disc_owner_tpl": "ನೀಡಿದ ರಿಯಾಯಿತಿ {amt} · {pct} ರಿಯಾಯಿತಿ", "disc_buyer_tpl": "ನಿಮ್ಮ ಉಳಿತಾಯ {amt} · {pct} ರಿಯಾಯಿತಿ", "apart_owner_tpl": "ಖರೀದಿದಾರ ಮತ್ತು ಮಾರಾಟಗಾರರ ನಡುವೆ {gap} ವ್ಯತ್ಯಾಸವಿದೆ", "apart_buyer_tpl": "ನಿಮ್ಮಲ್ಲಿ {gap} ವ್ಯತ್ಯಾಸವಿದೆ", "gapclosed_tpl": " · ವ್ಯತ್ಯಾಸ {pct}% ಕಡಿಮೆಯಾಗಿದೆ", "tile_final_price": "ಅಂತಿಮ ಬೆಲೆ", "tile_your_price": "ನಿಮ್ಮ ಬೆಲೆ", "order_placed": "ಆರ್ಡರ್ ನೀಡಲಾಗಿದೆ", "payment_received": "ಪಾವತಿ ಸ್ವೀಕರಿಸಲಾಗಿದೆ", "payment_successful": "ಪಾವತಿ ಯಶಸ್ವಿಯಾಗಿದೆ", "to_pay_on_delivery": "ಡೆಲಿವರಿಯಲ್ಲಿ ಪಾವತಿಸಿ", "paid_to_store": "QuidCraft ಮಳಿಗೆಗೆ ಪಾವತಿಸಲಾಗಿದೆ", "done": "ಪೂರ್ಣಗೊಂಡಿದೆ", "lead_paid_tpl": "ಧನ್ಯವಾದಗಳು. {amt} ಪಾವತಿಸಲಾಗಿದೆ.", "lead_cod_tpl": "ತಲುಪಿದ ನಂತರ ನೀವು {amt} ಪಾವತಿಸುವಿರಿ."}, "es": {"status_open": "Negociando", "status_deal": "Trato cerrado", "status_seller_walked": "El vendedor se retiró", "status_buyer_walked": "El comprador se retiró", "status_closed": "Cerrado, sin trato", "status_void": "Bloqueado por política", "stamp_sold": "VENDIDO", "stamp_paid": "PAGADO", "stamp_failed": "FALLIDO", "full_list": "Precio de lista completo, sin descuento aún", "disc_owner_tpl": "Descuento otorgado {amt} · {pct} de descuento", "disc_buyer_tpl": "Ahorras {amt} · {pct} de descuento", "apart_owner_tpl": "Comprador y vendedor difieren por {gap}", "apart_buyer_tpl": "Difieres por {gap}", "gapclosed_tpl": " · brecha {pct}% cerrada", "tile_final_price": "Precio final", "tile_your_price": "Tu precio", "order_placed": "Pedido realizado", "payment_received": "Pago recibido", "payment_successful": "Pago exitoso", "to_pay_on_delivery": "Pagar al recibir", "paid_to_store": "Pagado a la tienda QuidCraft", "done": "Listo", "lead_paid_tpl": "Gracias. {amt} pagado.", "lead_cod_tpl": "Pagarás {amt} cuando llegue."}, "fr": {"status_open": "Négociation en cours", "status_deal": "Accord conclu", "status_seller_walked": "Le vendeur s'est retiré", "status_buyer_walked": "L'acheteur s'est retiré", "status_closed": "Fermé, pas d'accord", "status_void": "Bloqué par la politique", "stamp_sold": "VENDU", "stamp_paid": "PAYÉ", "stamp_failed": "ÉCHOUÉ", "full_list": "Prix catalogue complet, pas encore de remise", "disc_owner_tpl": "Remise accordée {amt} · {pct} de remise", "disc_buyer_tpl": "Vous économisez {amt} · {pct} de remise", "apart_owner_tpl": "L'acheteur et le vendeur sont à {gap} d'écart", "apart_buyer_tpl": "Vous êtes à {gap} d'écart", "gapclosed_tpl": " · écart réduit de {pct}%", "tile_final_price": "Prix final", "tile_your_price": "Votre prix", "order_placed": "Commande passée", "payment_received": "Paiement reçu", "payment_successful": "Paiement réussi", "to_pay_on_delivery": "Payer à la livraison", "paid_to_store": "Payé au magasin QuidCraft", "done": "Terminé", "lead_paid_tpl": "Merci. {amt} payé.", "lead_cod_tpl": "Vous payerez {amt} à la livraison."}, "ar": {"status_open": "جارٍ التفاوض", "status_deal": "تمت الصفقة", "status_seller_walked": "انسحب البائع", "status_buyer_walked": "انسحب المشتري", "status_closed": "مغلق، بدون صفقة", "status_void": "محظور بسبب السياسة", "stamp_sold": "تم البيع", "stamp_paid": "تم الدفع", "stamp_failed": "فشل", "full_list": "السعر الكامل، لا يوجد خصم بعد", "disc_owner_tpl": "الخصم الممنوح {amt} · خصم {pct}", "disc_buyer_tpl": "وفرت {amt} · خصم {pct}", "apart_owner_tpl": "الفارق بين المشتري والبائع {gap}", "apart_buyer_tpl": "الفارق معك {gap}", "gapclosed_tpl": " · تم تضييق الفارق بنسبة {pct}%", "tile_final_price": "السعر النهائي", "tile_your_price": "سعرك", "order_placed": "تم إرسال الطلب", "payment_received": "تم استلام الدفع", "payment_successful": "تم الدفع بنجاح", "to_pay_on_delivery": "ادفع عند الاستلام", "paid_to_store": "تم الدفع لمتجر QuidCraft", "done": "تم", "lead_paid_tpl": "شكرًا. تم دفع {amt}.", "lead_cod_tpl": "ستدفع {amt} عند الوصول."}, "zh": {"status_open": "正在协商", "status_deal": "交易达成", "status_seller_walked": "卖家已离开", "status_buyer_walked": "买家已离开", "status_closed": "已关闭，未成交", "status_void": "因政策被阻止", "stamp_sold": "已售出", "stamp_paid": "已付款", "stamp_failed": "失败", "full_list": "原价，暂无折扣", "disc_owner_tpl": "已给折扣 {amt} · 折扣 {pct}", "disc_buyer_tpl": "您节省了 {amt} · 折扣 {pct}", "apart_owner_tpl": "买卖双方相差 {gap}", "apart_buyer_tpl": "你们相差 {gap}", "gapclosed_tpl": " · 差距已缩小 {pct}%", "tile_final_price": "最终价格", "tile_your_price": "您的出价", "order_placed": "订单已提交", "payment_received": "已收到付款", "payment_successful": "付款成功", "to_pay_on_delivery": "货到付款", "paid_to_store": "已付款给 QuidCraft 商店", "done": "完成", "lead_paid_tpl": "谢谢，已付款 {amt}。", "lead_cod_tpl": "货到时您将支付 {amt}。"}, "pt": {"status_open": "Negociando", "status_deal": "Negócio fechado", "status_seller_walked": "O vendedor saiu", "status_buyer_walked": "O comprador saiu", "status_closed": "Encerrado, sem acordo", "status_void": "Bloqueado pela política", "stamp_sold": "VENDIDO", "stamp_paid": "PAGO", "stamp_failed": "FALHOU", "full_list": "Preço de tabela completo, ainda sem desconto", "disc_owner_tpl": "Desconto concedido {amt} · {pct} de desconto", "disc_buyer_tpl": "Você economiza {amt} · {pct} de desconto", "apart_owner_tpl": "Comprador e vendedor estão a {gap} de diferença", "apart_buyer_tpl": "Você está a {gap} de diferença", "gapclosed_tpl": " · diferença reduzida em {pct}%", "tile_final_price": "Preço final", "tile_your_price": "Seu preço", "order_placed": "Pedido realizado", "payment_received": "Pagamento recebido", "payment_successful": "Pagamento aprovado", "to_pay_on_delivery": "Pagar na entrega", "paid_to_store": "Pago à loja QuidCraft", "done": "Concluído", "lead_paid_tpl": "Obrigado. {amt} pago.", "lead_cod_tpl": "Você pagará {amt} na entrega."}, "ru": {"status_open": "Идут переговоры", "status_deal": "Сделка заключена", "status_seller_walked": "Продавец вышел из переговоров", "status_buyer_walked": "Покупатель вышел из переговоров", "status_closed": "Закрыто, сделка не состоялась", "status_void": "Заблокировано политикой", "stamp_sold": "ПРОДАНО", "stamp_paid": "ОПЛАЧЕНО", "stamp_failed": "НЕ УДАЛОСЬ", "full_list": "Полная цена по прайсу, скидки пока нет", "disc_owner_tpl": "Предоставленная скидка {amt} · скидка {pct}", "disc_buyer_tpl": "Вы экономите {amt} · скидка {pct}", "apart_owner_tpl": "Разница между покупателем и продавцом — {gap}", "apart_buyer_tpl": "Ваша разница — {gap}", "gapclosed_tpl": " · разрыв сокращён на {pct}%", "tile_final_price": "Итоговая цена", "tile_your_price": "Ваша цена", "order_placed": "Заказ оформлен", "payment_received": "Платёж получен", "payment_successful": "Оплата прошла успешно", "to_pay_on_delivery": "Оплата при доставке", "paid_to_store": "Оплачено магазину QuidCraft", "done": "Готово", "lead_paid_tpl": "Спасибо. {amt} оплачено.", "lead_cod_tpl": "Вы оплатите {amt} при доставке."}};

/* ---- Buyer-language localization: result/outcome strings shown after a buyer bid, kept in whichever
   language the buyer spoke into the mic (voiceSetup() below wires #vlang -> VOICE.lang). Scope is
   deliberately narrow: only the negotiation's result/outcome display (status, stamp, discount, gap,
   price tile labels, payment/checkout screens) is localized -- the chat's own free-text NLU and the
   seller's generated reply text stay English-only; see docs/limitations.md. */
function curLang(){ return (VOICE&&VOICE.lang)||"en"; }
function T(key){ const d=I18N[curLang()]||I18N.en; return (key in d)?d[key]:(I18N.en[key]||key); }
function TT(key,vars){ let s=T(key); for(const k in (vars||{})) s=s.split("{"+k+"}").join(vars[k]); return s; }
const VOICE={rec:null,listening:false,speak:false,hands:false,heard:"",voice:null,ok:false,lang:"en"};
function prefs(){ try{ return JSON.parse(localStorage.getItem("voicePrefs")||"{}"); }catch(e){ return {}; } }
function savePrefs(){ try{ localStorage.setItem("voicePrefs",JSON.stringify({speak:VOICE.speak,hands:VOICE.hands,lang:VOICE.lang,voiceName:VOICE.voice&&VOICE.voice.name,voiceLang:VOICE.voice&&VOICE.voice.lang})); }catch(e){} }
function langInfo(){ return LANGS.find(l=>l.code===VOICE.lang)||LANGS[0]; }
function vstate(text,cls){ const s=$("#vstate"); if(!s) return; s.className="vstate"+(cls?" "+cls:"");
  s.innerHTML=text?(cls==="live"||cls==="speak"?'<span class="wave" aria-hidden="true"><i></i><i></i><i></i><i></i></span> ':"")+esc(text):""; }
// Ranks installed voices by how natural they tend to sound, instead of picking the first English match.
// Legacy SAPI4/5-era system voices (the ones that sound flat and robotic) score lowest; the newer neural/
// "Natural" voices Windows 11, Edge and Chrome ship score highest. This only picks a default -- the voice
// picker below always lets a person override it with whichever installed voice actually sounds best to them.
function voiceScore(v){
  let s=0; const n=v.name||"";
  if(/natural/i.test(n)) s+=100;          // Windows 11 / Edge online neural voices: by far the most human-sounding
  if(/neural|premium|enhanced|online/i.test(n)) s+=70;
  if(/google/i.test(n)) s+=60;            // Chrome's bundled voices: solid, clearly better than legacy SAPI
  if(v.lang==="en-IN") s+=15;
  else if(/^en-(GB|US|AU)/.test(v.lang)) s+=10;
  else if(v.lang.startsWith("en")) s+=5;
  if(/david|zira|mark|james\b/i.test(n)&&!/natural/i.test(n)) s-=30;   // old default Windows SAPI voices: the flattest-sounding ones
  return s;
}
function pickVoice(){
  if(!("speechSynthesis" in window)) return null;
  const vs=speechSynthesis.getVoices(); if(!vs.length) return null;
  const saved=prefs();
  if(saved.voiceName){ const m=vs.find(v=>v.name===saved.voiceName&&(!saved.voiceLang||v.lang===saved.voiceLang)); if(m) return m; }
  const en=vs.filter(v=>v.lang.startsWith("en"));
  const pool=en.length?en:vs;
  return pool.slice().sort((a,b)=>voiceScore(b)-voiceScore(a))[0]||null;
}
function fillVoiceList(){
  const sel=$("#vvoice"); if(!sel||!("speechSynthesis" in window)) return;
  const vs=speechSynthesis.getVoices(); if(!vs.length) return;
  const ranked=vs.slice().sort((a,b)=>voiceScore(b)-voiceScore(a));
  sel.innerHTML=ranked.map((v,i)=>`<option value="${i}">${esc(v.name)}${v.name.toLowerCase().includes(v.lang.toLowerCase())?"":" ("+esc(v.lang)+")"}</option>`).join("");
  sel.hidden=false; const t=$("#vtest"); if(t) t.hidden=false;
  const cur=VOICE.voice&&ranked.findIndex(v=>v.name===VOICE.voice.name&&v.lang===VOICE.voice.lang);
  sel.value=cur>-1?cur:0;
  sel.onchange=()=>{ VOICE.voice=ranked[+sel.value]||null; savePrefs(); };
}
function spoken(t){   // prices and symbols read naturally: "₹4,077" -> "4,077 rupees"
  return String(t).replace(/₹\s?([\d,]+)/g,"$1 rupees").replace(/×/g," times ").replace(/\s+/g," ").trim();
}
function speakText(t,after){
  if(!("speechSynthesis" in window)||!t){ if(after) after(); return; }
  try{ speechSynthesis.cancel(); const u=new SpeechSynthesisUtterance(spoken(t)); VOICE.voice=VOICE.voice||pickVoice();
    if(VOICE.voice){ u.voice=VOICE.voice; u.lang=VOICE.voice.lang; } else u.lang="en-IN";
    u.rate=1.03; vstate("Seller speaking","speak");
    u.onend=u.onerror=()=>{ vstate(""); if(after) after(); };
    speechSynthesis.speak(u); }catch(e){ if(after) after(); }
}
function voiceSetup(){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  const bar=$("#voicebar"), mic=$("#mic"); if(!bar||!mic) return;
  mic.hidden=false; bar.hidden=false; $("#vhint").hidden=false;      // always visible, so it is obvious the feature is there
  if(SR&&window.isSecureContext===false){ mic.hidden=true; $("#vhint").hidden=true; $("#vhands").parentElement.hidden=true; }  // plain http on a LAN address: browsers block the microphone, so don't offer it
  else if(!SR){ $("#vhands").parentElement.hidden=true;
    if(!("speechSynthesis" in window)) $("#vspeak").parentElement.hidden=true;
    vstate("Voice input needs Chrome, Edge or Safari."); }
  else VOICE.ok=true;
  const p=prefs(); VOICE.speak=!!p.speak; VOICE.hands=!!p.hands&&VOICE.ok; VOICE.lang=p.lang&&LANGS.some(l=>l.code===p.lang)?p.lang:"en";
  const vl=$("#vlang"); if(vl){ vl.value=VOICE.lang; vl.onchange=()=>{ VOICE.lang=vl.value; savePrefs();
    vstate(VOICE.lang==="en"?"":"Speak in "+langInfo().label.split(" · ")[0]+". Results will show in that language too.");
    if(desk) paintPanel(); }; }
  $("#vspeak").checked=VOICE.speak; $("#vhands").checked=VOICE.hands;
  $("#vspeak").onchange=e=>{ VOICE.speak=e.target.checked; if(!VOICE.speak&&"speechSynthesis" in window) speechSynthesis.cancel(); savePrefs(); };
  $("#vhands").onchange=e=>{ VOICE.hands=e.target.checked; if(VOICE.hands){ VOICE.speak=true; $("#vspeak").checked=true; } savePrefs();
    vstate(VOICE.hands?"Hands-free: tap the mic once, then just talk. The seller replies out loud and listens again.":""); };
  if("speechSynthesis" in window){
    const refreshVoices=()=>{ VOICE.voice=pickVoice(); fillVoiceList(); };
    speechSynthesis.onvoiceschanged=refreshVoices; refreshVoices();
    const t=$("#vtest"); if(t) t.onclick=()=>speakText("Hi, welcome in. What are you looking for today?");
  }
  mic.onclick=()=>{ if(!VOICE.ok){ toast("This browser can't turn speech into text. Open the page in Chrome, Edge or Safari to talk to the seller."); return; }
    VOICE.listening?stopListening(true):startListening(); };
  if(!VOICE.keyBound){ VOICE.keyBound=true; document.addEventListener("keydown",micKey); }
}
function micKey(e){   // "M" toggles the mic when not typing
  if(e.key!=="m"&&e.key!=="M") return; const t=e.target; if(t&&(t.tagName==="TEXTAREA"||t.tagName==="INPUT")) return;
  if(!$("#mic")||$("#mic").hidden||$("#paysuccess")) return; e.preventDefault(); $("#mic").click();
}
function startListening(){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition; if(!SR||VOICE.listening||busy) return;
  if(desk&&desk.status&&desk.status!=="open"&&desk.status!=="deal"){ toast("This negotiation is closed. Start a new one to talk again."); return; }
  if("speechSynthesis" in window) speechSynthesis.cancel();      // never listen to ourselves
  const r=new SR(); VOICE.rec=r; VOICE.heard="";
  r.lang=langInfo().bcp47; r.interimResults=true; r.continuous=false; r.maxAlternatives=1;
  const txt=$("#txt");
  r.onstart=()=>{ VOICE.listening=true; const m=$("#mic"); if(m){ m.classList.add("on"); m.setAttribute("aria-pressed","true"); m.setAttribute("aria-label","Stop listening"); } vstate("Listening…","live"); };
  r.onresult=e=>{ let fin="", tmp=""; for(let i=0;i<e.results.length;i++){ const s=e.results[i][0].transcript; if(e.results[i].isFinal) fin+=s; else tmp+=s; }
    VOICE.heard=(fin||tmp).trim(); if(txt){ txt.value=VOICE.heard; txt.oninput&&txt.oninput(); } };
  r.onerror=e=>{ const msg={"not-allowed":"Microphone access was blocked. Allow it in the browser's address bar, then try again.",
      "service-not-allowed":"Microphone access was blocked. Allow it in the browser's address bar, then try again.",
      "no-speech":"I didn't catch anything. Tap the mic and try again.","audio-capture":"No microphone was found.",
      "network":"Voice input needs an internet connection in this browser."}[e.error];
    if(msg) toast(msg); if(e.error==="not-allowed"||e.error==="service-not-allowed"){ VOICE.hands=false; const h=$("#vhands"); if(h) h.checked=false; } };
  r.onend=()=>{ const said=VOICE.heard.slice(0,600); VOICE.listening=false; VOICE.rec=null;
    const m=$("#mic"); if(m){ m.classList.remove("on"); m.setAttribute("aria-pressed","false"); m.setAttribute("aria-label","Speak your message"); }
    vstate("");
    if(said&&!VOICE.cancelled){ voiceSend(said); } VOICE.cancelled=false; };
  try{ r.start(); }catch(e){ VOICE.listening=false; }
}
function stopListening(send){ if(VOICE.rec){ VOICE.cancelled=!send; try{ VOICE.rec.stop(); }catch(e){} } }
function voiceSend(said){
  // spoken "yes / deal / I accept" closes on the offer on the table, exactly like the Accept button
  const t=said.toLowerCase().replace(/[.!?]/g,"").trim();
  if(desk&&desk.status==="deal"&&!desk.payment&&/\b(pay|pay now|checkout|check out)\b/.test(t)){ $("#txt").value=""; openCheckout(); return; }
  send(said,{});
}
function speakReply(before){   // read aloud every seller line that arrived with this reply
  if(!VOICE.speak||!desk||!desk.chat) { if(VOICE.hands) relisten(); return; }
  const fresh=desk.chat.slice(before).filter(m=>m.role==="seller").map(m=>m.text).join(" ");
  if(!fresh){ if(VOICE.hands) relisten(); return; }
  speakText(fresh,()=>{ if(VOICE.hands) relisten(); });
}
function relisten(){
  if(!VOICE.hands||!VOICE.ok||CUR!=="negotiate"||$("#paysuccess")||$("#co")) return;
  if(desk&&desk.status!=="open") return;                  // deal done or closed: stop the loop
  setTimeout(()=>{ if(!VOICE.listening&&!busy) startListening(); },350);
}
const MAX_CART_ITEMS=12;
function drawPicker(q){
  const rows=S.inventory.filter(i=>(i.name+i.sku+i.category).toLowerCase().includes(q)).slice(0,40);
  $("#plist").innerHTML=rows.map(i=>'<button type="button" role="option" data-sku="'+i.sku+'"'+(i.stock?"":" disabled")+'><span>'+esc(i.name)+'</span><span class="muted">'+fmt(i.price)+(i.stock?"":" \u00b7 out of stock")+'</span><span class="addchip">'+(i.stock?"+ Add":"")+'</span></button>').join("")||'<p class="empty">No match.</p>';
  document.querySelectorAll("#plist button").forEach(b=>{ if(b.disabled) return; b.onclick=()=>{const i=S.inventory.find(x=>x.sku===b.dataset.sku); if(i) addToCart(i.sku,i.name);}; });
}
/* ---- shopping cart: add several items by clicking, then start one negotiation over all of them ----
   Mirrors "Add to Cart" on an ordinary shopping site. Only usable before a negotiation starts: once it
   has, the seller (by design) keeps the deal to the items named in the opening message. */
function addToCart(sku,name){
  const existing=cart.find(c=>c.sku===sku);
  if(existing){ existing.qty=Math.min(99,existing.qty+1); }
  else if(cart.length<MAX_CART_ITEMS){ cart.push({sku,name,qty:1}); }
  else { toast("You can add up to "+MAX_CART_ITEMS+" different items to the cart."); return; }
  drawCart(); toast("Added "+name.split(",")[0]+" to cart");
}
function drawCart(){
  const a=$("#attach"); if(!a) return;
  if(!cart.length){ a.innerHTML=""; return; }
  const total=cart.reduce((sum,c)=>{const i=S.inventory.find(x=>x.sku===c.sku); return sum+c.qty*(i?i.price:0);},0);
  a.innerHTML='<div class="cart">'
    +cart.map(c=>'<div class="cartline"><span>'+esc(c.name.split(",")[0])+'</span>'
      +'<label>Qty <input type="number" min="1" max="99" value="'+c.qty+'" data-qty="'+c.sku+'" aria-label="Quantity for '+esc(c.name)+'"></label>'
      +'<button class="ghost small" data-rm="'+c.sku+'" type="button" aria-label="Remove '+esc(c.name)+' from cart">Remove</button></div>').join("")
    +'<div class="cartfoot"><span class="muted">'+cart.length+' item'+(cart.length>1?"s":"")+' in cart \u00b7 list '+fmt(total)+'</span>'
    +'<button class="ghost small" type="button" id="cartclear">Clear cart</button>'
    +'<button type="button" id="cartgo">Start negotiating</button></div></div>';
  document.querySelectorAll("[data-qty]").forEach(inp=>inp.oninput=e=>{ const c=cart.find(x=>x.sku===inp.dataset.qty); if(c) c.qty=Math.max(1,Math.min(99,parseInt(e.target.value)||1)); });
  document.querySelectorAll("[data-rm]").forEach(b=>b.onclick=()=>{ cart=cart.filter(x=>x.sku!==b.dataset.rm); drawCart(); });
  $("#cartclear").onclick=()=>{ cart=[]; drawCart(); };
  $("#cartgo").onclick=submitCart;
}
function submitCart(){
  if(!cart.length||desk) return;
  const text=$("#txt").value.trim(), items=cart.map(c=>({sku:c.sku,qty:c.qty}));
  cart=[]; drawCart();
  send(text,{action:"cart",items});
}
function submit(){
  const text=$("#txt").value.trim();
  if(cart.length&&!desk) submitCart();
  else if(text) send(text,{});
}
async function send(text,extra){
  if(busy) return; busy=true;
  const label=text||({better:"Can you offer me a better price?",accept:"I accept your offer.",walk:"No thanks, I'll leave it here.",select:"Selecting a product...",cart:"Starting a negotiation over my cart..."}[extra.action]||"");
  pendingMsg=label; $("#txt").value=""; $("#txt").style.height="auto"; paint();
  const before=desk&&desk.chat?desk.chat.length:0;
  let r; try{ [r]=await Promise.all([post("/api/chat",Object.assign({session,view:role,text},extra)),new Promise(res=>setTimeout(res,matchMedia("(prefers-reduced-motion:reduce)").matches?0:240))]); }
  catch(e){ r={error:"The server didn\u2019t respond. Check that app/server.py is still running, then send again."}; }
  busy=false; pendingMsg=null;
  if(r.chat){ desk=r; session=r.session; if(r.deal||["seller_walked","buyer_walked","closed"].includes(r.status)) S=await getState(); }
  if(r.error) toast(r.error);
  paint();
  if(r.chat) speakReply(before);
}
async function setRole(r){
  if(r==="owner"&&!isOwner()){ const pw=prompt("Owner password"); if(!pw||!(await unlock(pw))){ toast("Owner view needs the owner password."); return; } }
  role=r; if(desk){ post("/api/chat",{session,view:role,text:""}).then(x=>{ if(x.chat){desk=x;} paint(); }); } else paint(); }

/* parse prices out of the chat text so each message can show what was offered, and how it moved */
const RUP=t=>[...String(t||"").matchAll(/₹\s?([\d,]+)/g)].map(x=>parseInt(x[1].replace(/,/g,""),10)).filter(x=>x>0);
function msgMeta(msgs){
  const out=[], sellers=[]; let lastS=null, lastB=null, pk=0; const OFFS=((desk&&desk.ladder&&desk.ladder.offers)||[]).filter(o=>o.ratio).sort((x,y)=>x.round-y.round).map(o=>o.ratio.total);
  msgs.forEach((m,i)=>{
    if(m.role==="seller"&&m.combo){ out[i]={combo:m.combo}; sellers.push(i); return; }   /* a combo is a side offer: no price step, no arrow */
    if(m.role==="seller"){ const a=RUP(m.text); let p=null;
      /* the ladder holds the seller's real offer per round; use it to pick the right amount out of the sentence */
      const want=OFFS[pk]; if(want!=null&&a.includes(want)) p=want; else if(a.length) p=a.filter(x=>OFFS.includes(x)).pop()||a[a.length-1];
      const o={};
      if(p!=null){ o.price=p; o.delta=lastS==null?null:p-lastS; o.list=lastS==null; lastS=p; sellers.push(i); pk++; } out[i]=o; }
    else { const a=RUP(m.text), p=a.length?a[0]:null; const o={}; if(p!=null){ o.price=p; o.vs=lastS!=null?lastS-p:null; lastB=p; } out[i]=o; }
  });
  const N=sellers.length, base=desk&&desk.round?desk.round-N:0;
  sellers.forEach((i,k)=>{ out[i].round=Math.max(1,k+1+base); });
  return out;
}
function bubble(m,meta){
  meta=meta||{};
  if(m.role==="buyer"){
    const chip=meta.price!=null?'<div class="offchip buyer"><span>'+(meta.name?'Buyer offered':'You offered')+'</span><b>'+fmt(meta.price)+'</b>'+(meta.vs>0?'<em>'+fmt(meta.vs)+' below the ask</em>':'')+'</div>':"";
    return '<div class="row-b"><div class="mcol"><div class="mh"><b>'+(meta.name||'You')+'</b>'+(meta.flag?'<span class="flag">Manipulation attempt</span>':'')+(meta.name&&meta.round?'<span class="rd">Round '+meta.round+'</span>':'')+'</div><div class="msg b"><span class="sr">You: </span>'+rich(m.text)+'</div>'+chip+'</div><span class="av b" aria-hidden="true">'+(meta.av||'Y')+'</span></div>';
  }
  let chip="";
  if(meta.combo){ const c=meta.combo; chip='<div class="offchip seller"><span>'+(c.deal?"Combo agreed":"Combo offer")+'</span><b>'+fmt(c.total)+'</b><em>'+c.items+' items \u00b7 '+c.pct+'% off list</em></div>'; }
  else if(meta.price!=null){
    const d=meta.delta, tr=d==null?"":(d<0?'<em class="dn">↓ '+fmt(-d)+' lower than last offer</em>':d>0?'<em class="up">↑ '+fmt(d)+'</em>':'<em>Held firm</em>');
    chip='<div class="offchip seller"><span>'+(meta.list?"Asking price":"Seller offers")+'</span><b>'+fmt(meta.price)+'</b>'+tr+'</div>';
  }
  return '<div class="row-s'+(meta.base?' base':'')+'"><span class="av'+(meta.base?' base':'')+'" aria-hidden="true">'+(meta.sav||'S')+'</span><div class="mcol"><div class="mh"><b>'+(meta.sname||'Seller')+'</b><span class="who">'+(meta.swho||'Store agent')+'</span>'+(meta.round?'<span class="rd">Round '+meta.round+'</span>':'')+'</div><div class="msg s"><span class="sr">Seller: </span>'+rich(m.text)+'</div>'+chip+'</div></div>';
}
function msgHTML(m,isLast,meta){
  let h=bubble(m,meta);
  if(m.cards&&m.cards.length) h+='<div class="cards">'+m.cards.map(c=>'<div class="pc"><b>'+esc(c.name)+'</b><span class="m">'+esc(c.category)+' \u00b7 '+esc(c.brand)+'</span><span class="pr">'+fmt(c.price)+'</span><div class="bt">'+availChip(c.availability)+'<button class="small" data-pick="'+c.sku+'" type="button"'+(c.availability==="Out of stock"||(desk&&desk.status!=="open")?" disabled":"")+'>Select</button></div></div>').join("")+'</div>';
  const dup=["Can you offer me a better price?","I accept your offer","No thanks, I'll leave it"], sg=(m.suggestions||[]).filter(s=>!(desk&&desk.can_accept&&dup.includes(s)));
  if(isLast&&m.role==="seller"&&sg.length&&(!desk||desk.status==="open")) h+='<div class="chips">'+sg.map(t=>'<button type="button" data-say="'+esc(t)+'">'+esc(t)+'</button>').join("")+'</div>';
  return h;
}

function paintStrip(){
  const el=$("#dealstrip"); if(!el) return;
  const p=desk&&desk.panel&&desk.panel.lines.length&&desk.round?desk.panel:null;
  if(!p){ el.hidden=true; return; }
  el.hidden=false;
  const ask=p.offer_total, bid=p.bid_total||0, gap=bid&&ask>bid?ask-bid:0, off=p.list_total-ask, done=desk.status==="deal";
  const cell=(cls,lab,val,sub)=>'<div class="ds '+cls+'"><span class="dl">'+lab+'</span><b>'+val+'</b><span class="dsub">'+sub+'</span></div>';
  el.innerHTML=cell("s",done?"Agreed price":"Seller asks",fmt(ask),off>0?fmt(off)+" off list":"At list price")
    +cell("b","Your last offer",bid?fmt(bid):"–",bid?(ask>bid?fmt(ask-bid)+" below the ask":"Matches the ask"):"Not made yet")
    +cell("g",done?"Result":"Gap",done?"Deal":(gap?fmt(gap):"–"),done?"Closed in "+rnds(Math.min(desk.round,desk.max_rounds)):(gap?"Still apart":"Make an offer"))
    +'<div class="ds r"><span class="dl">Round</span><b>'+Math.min(desk.round,desk.max_rounds)+'<small> / '+desk.max_rounds+'</small></b><div class="rbar"><i style="width:'+Math.min(100,100*desk.round/desk.max_rounds)+'%"></i></div></div>';
}
function paint(){
  const chat=$("#chat"); if(!chat) return;
  if(PREV.sess!==session){ PREV.sess=session; PREV.msgs=0; PREV.rounds=0; PREV.active=false; PREV.stack=[]; }
  const msgs=desk?desk.chat:[]; let h="";
  if(!msgs.length&&!pendingMsg) h=bubble({role:"seller",text:"Hi, welcome in. What are you looking for today? Pick something from the shelf or tell me the item and how many, and we can sort out a price."})
     +'<ol class="howto" aria-label="How it works"><li><b>1</b>Pick an item</li><li><b>2</b>Haggle with the price dial</li><li><b>3</b>Shake hands and pay</li></ol>'
     +'<div class="shelf">'+shelf().map(i=>'<div class="pc" data-pick="'+i.sku+'" role="button" tabindex="0" aria-label="Add '+esc(i.name)+' to cart"><b>'+esc(i.name.split(",")[0])+'</b><span class="m">'+esc(i.category)+(i.name.includes(",")?' \u00b7 '+esc(i.name.split(",").slice(1).join(",").trim()):"")+'</span><span class="pr">'+fmt(i.price)+'</span><span class="addchip">+ Add to cart</span></div>').join("")+'</div>'
     +'<button type="button" class="more" id="more">Search all '+S.inventory.length+' products</button>'
     +'<div class="chips">'+PROMPTS.map(t=>'<button type="button" data-say="'+esc(t)+'">'+esc(t)+'</button>').join("")+'</div>';
  else{ const META=msgMeta(msgs); h=msgs.map((m,i)=>msgHTML(m,i===msgs.length-1&&!pendingMsg,META[i])).join(""); if(pendingMsg) h+=bubble({role:"buyer",text:pendingMsg}); }
  if(busy) h+='<div class="row-s" aria-label="The seller is typing"><span class="av" aria-hidden="true">S</span><div class="msg s typing"><i></i><i></i><i></i></div></div>';
  chat.innerHTML=h; { const rows=[...chat.querySelectorAll(".row-s,.row-b,.howto,.shelf,.chips,.cards")]; rows.forEach((r,i)=>{ if(i>=PREV.msgs){ r.classList.add("enter"); r.style.setProperty("--d",Math.min(6,i-PREV.msgs)*70+"ms"); } }); PREV.msgs=rows.length; }
  chat.scrollTo({top:chat.scrollHeight,behavior:PREV.msgs>1?"smooth":"auto"});
  chat.querySelectorAll("[data-say]").forEach(b=>b.onclick=()=>send(b.dataset.say,{}));
  chat.querySelectorAll("[data-pick]").forEach(b=>{ b.onclick=()=>{ if(!desk){ const i=S.inventory.find(x=>x.sku===b.dataset.pick); if(i) addToCart(i.sku,i.name); } else send("",{action:"select",sku:b.dataset.pick}); };
    b.onkeydown=e=>{ if(e.key==="Enter"||e.key===" "){ e.preventDefault(); b.click(); } }; });
  const mb=$("#more"); if(mb) mb.onclick=()=>$("#pick").click();
  const st=desk?desk.status:"open", done=desk&&st!=="open";
  $("#dot").className="dot"+(busy?" busy":""); $("#activity").innerHTML=busy?'<span class="dot busy"></span>Checking stock and working out a price...':(desk&&desk.steps.length?'<span class="dot"></span>'+esc(desk.steps[desk.steps.length-1]):"");
  $("#roundtxt").textContent=desk&&desk.round?"Round "+Math.min(desk.round,desk.max_rounds)+" of "+desk.max_rounds:"Ready";
  { const fl=!!(desk&&FAILED_ST.includes(desk.status)), dl=!!(desk&&desk.status==="deal"), dt=$("#dot"); if(dt){ dt.classList.toggle("fail",fl); dt.title=fl?"Deal failed":dl?"Deal closed":"Working"; }
    if(fl) $("#roundtxt").textContent="Deal failed · round "+Math.min(desk.round,desk.max_rounds); }
  $("#send").disabled=busy||done; $("#txt").disabled=done; { const m=$("#mic"); if(m) m.disabled=busy||done; } $("#pick").disabled=done;
  $("#txt").placeholder=done?(innerWidth<600?"Chat ended. Start a new one.":"This chat has ended. Start a new one to keep going."):"Type a message\u2026";
  if(done){ chat.insertAdjacentHTML("beforeend",'<div class="chips" style="align-self:center;margin-left:0"><button type="button" id="again2">Start a new negotiation</button></div>'); chat.scrollTop=chat.scrollHeight; const b=$("#again2"); if(b) b.onclick=()=>$("#again").click();
    if(desk&&desk.status==="deal"){ chat.insertAdjacentHTML("beforeend",'<div class="paybox"><p>'+(desk.payment?"Paid with "+esc(desk.payment.label)+". Your order is confirmed.":"Pay now to confirm this deal")+'</p>'+(desk.payment?'':'<button type="button" id="paynow">Pay now</button>')+'</div>'); chat.scrollTop=chat.scrollHeight; const pb=$("#paynow"); if(pb) pb.onclick=openCheckout; }
  }
  if(desk&&desk.status==="deal"&&!desk.payment&&checkoutFor!==session){ checkoutFor=session; setTimeout(openCheckout,300); }
  const pill=$("#pill"), pp=desk&&desk.panel&&desk.panel.lines.length?desk.panel.offer_total:null; pill.hidden=pp==null; if(pp!=null) pill.textContent=fmt(pp);
  drawHaggle(); paintPanel(); paintStrip();
}

/* ---- a few real products to start from: one in-stock item per category ---- */
function shelf(){ const seen={}, out=[];
  [...S.inventory].filter(i=>i.stock>3).sort((a,b)=>b.stock-a.stock).forEach(i=>{ if(!seen[i.category]&&out.length<6){ seen[i.category]=1; out.push(i); } });
  return out; }
/* ---- the price dial: haggle without typing ---- */
function drawHaggle(){
  const el=$("#haggle"); if(!el) return;
  const started=!!(desk&&desk.round); $(".quick").hidden=started; if(started){ const pk=$("#picker"); if(pk) pk.hidden=true; }
  const open=desk&&desk.status==="open"&&desk.can_accept&&desk.panel&&desk.panel.lines.length;
  if(!open){ el.innerHTML=""; return; }
  const p=desk.panel, cur=p.offer_total, list=p.list_total, step=list>=20000?100:list>=4000?50:10;
  const lo=Math.floor(list*0.5/step)*step, hi=Math.max(lo+step,Math.floor((cur-1)/step)*step), clamp=v=>Math.min(hi,Math.max(lo,Math.round(v/step)*step));
  const key=session+":"+cur;
  if(offerFor!==key){ offerFor=key; offerVal=clamp(p.bid_total?(p.bid_total+cur)/2:cur*0.9); }
  el.innerHTML='<div class="offerbar ob2" title="Slide between '+fmt(lo)+' and the seller’s '+fmt(cur)+'"><div><label for="amt" class="sr">Your offer</label><div class="stepper"><button type="button" id="om" aria-label="Lower your offer by '+fmt(step)+'">\u2212</button>'
    +'<input class="amt" id="amt" inputmode="numeric" autocomplete="off" aria-label="Your offer in rupees"><button type="button" id="op" aria-label="Raise your offer by '+fmt(step)+'">+</button></div></div>'
    +'<div class="rng"><input type="range" id="orng" min="'+lo+'" max="'+hi+'" step="'+step+'" aria-label="Your offer"><div class="rangel"><span>'+fmt(lo)+'</span><span>Seller asks '+fmt(cur)+'</span></div></div>'
    +'<button type="button" id="osend"></button></div>'
    +'<div class="acts"><button type="button" class="go" id="qaccept">Accept '+fmt(cur)+'</button><button type="button" class="ghost" id="qbetter">Ask for less</button><button type="button" class="ghost" id="qwalk">Leave</button></div>';
  const set=v=>{ offerVal=clamp(v); $("#amt").value=fmt(offerVal); $("#orng").value=offerVal; $("#osend").textContent="Offer "+fmt(offerVal); };
  set(offerVal);
  $("#om").onclick=()=>set(offerVal-step); $("#op").onclick=()=>set(offerVal+step);
  $("#orng").oninput=e=>set(+e.target.value);
  $("#amt").onchange=e=>{ const n=parseInt(String(e.target.value).replace(/[^\d]/g,""),10); set(isNaN(n)?offerVal:n); };
  $("#amt").onkeydown=e=>{ if(e.key==="Enter"){ e.preventDefault(); $("#amt").onchange(e); $("#osend").click(); } if(e.key==="ArrowUp"){e.preventDefault();set(offerVal+step);} if(e.key==="ArrowDown"){e.preventDefault();set(offerVal-step);} };
  $("#osend").onclick=()=>send("Can you do "+fmt(offerVal)+"?",{});
  $("#qaccept").onclick=()=>send("",{action:"accept"}); $("#qbetter").onclick=()=>send("",{action:"better"}); $("#qwalk").onclick=()=>send("",{action:"walk"});
  el.querySelectorAll("button,input").forEach(b=>b.disabled=busy);
}

/* ---- simulated checkout: opens when a deal closes ---- */
let checkoutFor=null, coMethod="upi";
function closeCheckout(){ const o=$("#co"); if(o) o.remove(); document.removeEventListener("keydown",coKey); }
function coKey(e){ if(e.key==="Escape") closeCheckout(); }
function coOrder(){ const p=desk.panel; return '<div class="order">'+p.lines.map(l=>'<div class="ln"><span>'+l.qty+' \u00d7 '+esc(l.name)+'</span><span>'+fmt(l.unit_price*l.qty)+'</span></div>').join("")
  +'<div class="tot"><span>Total to pay</span><b>'+fmt(p.offer_total)+'</b></div><div class="note">The price you agreed. Nothing is added on top.</div></div>'; }
function openCheckout(){
  if(!desk||desk.status!=="deal"||!desk.panel||!desk.panel.lines.length||$("#co")) return;
  if(desk.payment){ return showPaid(desk.payment); }
  const o=document.createElement("div"); o.className="overlay"; o.id="co"; o.setAttribute("role","dialog"); o.setAttribute("aria-modal","true"); o.setAttribute("aria-labelledby","co-t");
  o.innerHTML='<div class="sheet"><button class="x" type="button" id="cox" aria-label="Close">\u00d7</button><div id="cob"></div></div>';
  document.body.appendChild(o); document.addEventListener("keydown",coKey);
  o.onclick=e=>{ if(e.target===o) closeCheckout(); }; $("#cox").onclick=closeCheckout;
  confirmStep();
}
/* step 1: the deal is agreed, but it is only confirmed once the buyer pays */
function confirmStep(){
  $("#cob").innerHTML='<h3 id="co-t">Pay now to confirm this deal</h3><p class="lead">You and the seller have agreed a price. The order is confirmed once you pay.</p>'+coOrder()
   +'<button class="pay" type="button" id="copay1">Pay now</button><p class="fine">Demo checkout. No real payment is taken and no card or bank details are collected.</p>';
  $("#copay1").onclick=methodsStep; $("#copay1").focus();
}
/* step 2: choose how to pay, then pay */
function methodsStep(){
  const M=[["upi","UPI","Pay with any UPI app"],["card","Card","Credit or debit card"],["netbanking","Net banking","Pay from your bank account"],["cod","Cash on delivery","Pay when it arrives"]];
  const label=()=>coMethod==="cod"?"Place order":"Pay "+fmt(desk.panel.offer_total);
  $("#cob").innerHTML='<button class="ghost small" type="button" id="coback">Back</button><h3 id="co-t" style="margin:10px 0 12px">Choose a payment method</h3>'+coOrder()
   +'<fieldset class="methods"><legend class="sr">Payment method</legend>'+M.map(m=>'<label><input type="radio" name="pm" value="'+m[0]+'"'+(m[0]===coMethod?" checked":"")+'><span><b>'+m[1]+'</b><small>'+m[2]+'</small></span></label>').join("")+'</fieldset>'
   +'<button class="pay" type="button" id="copay">'+label()+'</button><p class="fine">Demo checkout. No real payment is taken and no card or bank details are collected.</p>';
  $("#coback").onclick=confirmStep;
  document.querySelectorAll("#co input[name=pm]").forEach(r=>r.onchange=()=>{ coMethod=r.value; $("#copay").textContent=label(); });
  $("#copay").onclick=async()=>{
    $("#cob").innerHTML='<div class="center"><div class="spin" role="status" aria-label="Processing"></div><h3>'+(coMethod==="cod"?"Placing your order":"Confirming your payment")+'</h3><p class="lead">This takes a moment.</p></div>';
    const [r]=await Promise.all([post("/api/pay",{session,method:coMethod}),new Promise(res=>setTimeout(res,650))]);
    if(r.payment){ desk.payment=r.payment; closeCheckout(); showSuccess(r.payment); paint(); }
    else{ $("#cob").innerHTML='<div class="center"><h3>Payment did not go through</h3><p class="lead">'+esc(r.error||"Something went wrong.")+'</p><button type="button" id="coretry">Try again</button></div>'; $("#coretry").onclick=confirmStep; }
  };
  $("#copay").focus();
}
/* full-screen success, like a UPI app: animated tick, the amount, then the receipt */
function successChime(){
  try{ const A=window.AudioContext||window.webkitAudioContext; if(!A) return; const c=new A(), t=c.currentTime;
    [[880,0],[1318.5,.12]].forEach(([f,d])=>{ const o=c.createOscillator(), g=c.createGain(); o.type="sine"; o.frequency.value=f;
      g.gain.setValueAtTime(0,t+d); g.gain.linearRampToValueAtTime(.18,t+d+.02); g.gain.exponentialRampToValueAtTime(.001,t+d+.45);
      o.connect(g).connect(c.destination); o.start(t+d); o.stop(t+d+.5); });
    setTimeout(()=>c.close(),1200); }catch(e){}
}
function showSuccess(pay){
  const old=$("#paysuccess"); if(old) old.remove();
  const cod=pay.method==="cod", when=new Date();
  const d=document.createElement("div"); d.id="paysuccess"; d.className="paysuccess"+(cod?" cod":"");
  d.setAttribute("role","alertdialog"); d.setAttribute("aria-modal","true"); d.setAttribute("aria-labelledby","ps-t");
  d.innerHTML='<div class="ring" aria-hidden="true"><span class="ripple"></span><svg viewBox="0 0 52 52"><path d="M14 27 l8 8 l17 -18"/></svg></div>'
   +'<div class="ps-title" id="ps-t">'+T(cod?"order_placed":"payment_successful")+'</div>'
   +'<div class="ps-amt">'+fmt(pay.amount)+'</div>'
   +'<div class="ps-to">'+T(cod?"to_pay_on_delivery":"paid_to_store")+'</div>'
   +'<div class="ps-meta"><span>Order ID</span> '+esc(pay.order_id)+'<br><span>Method</span> '+esc(pay.label)+'<br><span>Date</span> '
   +when.toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric"})+', '+when.toLocaleTimeString("en-IN",{hour:"2-digit",minute:"2-digit"})+'</div>'
   +'<button type="button" class="ps-done" id="psdone">'+T("done")+'</button><div class="ps-fine">Demo checkout. No real money was moved.</div>';
  document.body.appendChild(d);
  if(navigator.vibrate) try{ navigator.vibrate([60,40,60]); }catch(e){}
  successChime();
  if(typeof speakText==="function" && VOICE.speak) speakText((cod?"Order placed. ":"Payment successful. ")+fmt(pay.amount)+(cod?" to pay on delivery.":" paid."));
  const close=()=>{ d.remove(); document.removeEventListener("keydown",esc_); showPaid(pay); };
  const esc_=e=>{ if(e.key==="Escape"||e.key==="Enter"){ e.preventDefault(); close(); } };
  document.addEventListener("keydown",esc_);
  $("#psdone").onclick=close; setTimeout(()=>{ const b=$("#psdone"); if(b) b.focus(); },900);
}
function showPaid(pay){
  let o=$("#co"); if(!o){ const d=document.createElement("div"); d.className="overlay"; d.id="co"; d.setAttribute("role","dialog"); d.setAttribute("aria-modal","true"); d.innerHTML='<div class="sheet"><button class="x" type="button" id="cox" aria-label="Close">\u00d7</button><div id="cob"></div></div>'; document.body.appendChild(d); d.onclick=e=>{ if(e.target===d) closeCheckout(); }; document.addEventListener("keydown",coKey); o=d; $("#cox").onclick=closeCheckout; }
  const cod=pay.method==="cod";
  $("#cob").innerHTML='<div class="center"><div class="tick" aria-hidden="true">'+IC("check")+'</div><h3>'+T(cod?"order_placed":"payment_received")+'</h3><p class="lead">'+TT(cod?"lead_cod_tpl":"lead_paid_tpl",{amt:fmt(pay.amount)})+'</p></div>'
   +'<div class="receipt"><dl class="kv"><dt>Order</dt><dd>'+esc(pay.order_id)+'</dd><dt>Items</dt><dd>'+desk.panel.lines.map(l=>l.qty+" \u00d7 "+esc(l.name.split(",")[0])).join("<br>")+'</dd><dt>Paid with</dt><dd>'+esc(pay.label)+'</dd><dt>Amount</dt><dd>'+fmt(pay.amount)+'</dd></dl></div>'
   +'<div class="two"><button type="button" class="ghost" id="coback">Back to chat</button><button type="button" id="conew">New negotiation</button></div><p class="fine">Demo checkout. No real payment was taken.</p>';
  $("#coback").onclick=closeCheckout; $("#conew").onclick=()=>{ closeCheckout(); $("#again").click(); };
}
let shownPrice=null;
function tween(el,to){
  const from=shownPrice==null?to:shownPrice; shownPrice=to;
  if(from===to||matchMedia("(prefers-reduced-motion:reduce)").matches){ el.textContent=fmt(to); return; }
  const t0=performance.now(), dur=420;
  const step=t=>{ const k=Math.min(1,(t-t0)/dur), e=1-Math.pow(1-k,3); el.textContent=fmt(from+(to-from)*e); if(k<1) requestAnimationFrame(step); else el.textContent=fmt(to); };
  requestAnimationFrame(step);
}
let PREV={sess:null,msgs:0,rounds:0,active:false,stack:[]}, ROUNDS_NOW=0, DET_OPEN=false;
function paintPanel(){
  const side=$("#side"); if(!side) return; const owner=role==="owner";
  const seg='<div class="viewsw big"><span>See this deal as</span><div class="seg" role="group" aria-label="See this deal as"><button type="button" class="'+(owner?"on":"")+'" id="vo" aria-pressed="'+owner+'">Store owner</button><button type="button" class="'+(!owner?"on":"")+'" id="vb" aria-pressed="'+(!owner)+'">Buyer</button></div><em>'+(owner?"Cost, floor and profit visible":"Only what a customer sees")+'</em></div>';
  const blank=!desk||!desk.round||!desk.panel||!desk.panel.lines.length;
  if(blank){
    shownPrice=null; PREV.active=false; PREV.stack=[];
    side.innerHTML='<div class="stage-top enter"><span class="stat"><i></i>Ready when you are</span>'+seg+'</div>'
      +'<div class="tag-wrap enter" style="--d:90ms"><div class="tag blank idle"><div class="orb" aria-hidden="true"><span>₹</span></div><div class="what">Nothing priced yet</div><span class="now">₹ –</span><div class="was">Pick an item or tell the seller what you need. The price lands here and moves with every round.</div>'
      +'<ol class="steps"><li><b>1</b>Choose an item</li><li><b>2</b>Make an offer</li><li><b>3</b>Watch the price move</li></ol>'
      +(owner?'<p class="onote">As the owner you also see cost, profit and the lowest price allowed. Switch to Buyer to see only what a customer sees.</p>':'')+'</div></div>';
    wireSeg(); return;
  }
  const enter=!PREV.active, p=desk.panel, [,tone]=STATUS[desk.status]||[desk.status,"neutral"], lab=T("status_"+desk.status);
  const E=d=>enter?' enter" style="--d:'+d+'ms':'';
  const names=p.lines.map(l=>l.qty+" × "+esc(l.name.split(",")[0])).join(", ");
  const list=p.list_total, cost=p.offer_total-p.profit, disc=Math.max(0,list-p.offer_total), W=v=>(100*Math.max(0,v)/(list||1));
  rememberReason(desk);
  let h='<div class="stage-top"><span class="stat '+tone+'"><i></i>'+esc(lab)+'<em title="The live desk allows '+desk.max_rounds+' rounds; the competition harness uses 10.">Round '+Math.min(desk.round,desk.max_rounds)+' of '+desk.max_rounds+(desk.max_rounds>10?' · live desk':'')+'</em></span>'+seg+'</div>';
  h+='<div class="tag-wrap'+E(0)+'"><div class="tag"><div class="what">'+names+'</div><span class="now" id="now">'+fmt(shownPrice==null?p.offer_total:shownPrice)+'</span>'
    +'<div class="was">'+(disc>0?'<s>'+fmt(list)+'</s><span class="off">'+TT(owner?"disc_owner_tpl":"disc_buyer_tpl",{amt:fmt(disc),pct:pct(p.discount,0)})+'</span>':'<span class="full">'+T("full_list")+'</span>')
    +(desk.proof?'<button type="button" class="sigb '+(desk.proof.verified?"ok":"bad")+'" id="sigb" title="Open the signed proof">'+(desk.proof.verified?'<i>'+IC("check")+'</i>'+(desk.proof.kind==="deal"?"Signed receipt":"Signed offer")+' · verified':'<i>'+IC("alert")+'</i>Signature check failed')+'</button>':'')+'</div>'
    +gapHTML(p,owner)+stampHTML()+'</div></div>';
  /* the four numbers that matter, each with its own colour */
  const M=owner
   ?[["cost","Cost to store",fmt(cost),"What the item cost"],["prof","Profit",fmt(p.profit),pct(p.margin)+" margin"],["disc","Discount given",fmt(disc),disc?pct(p.discount)+" off list":"None yet"],["min","Lowest allowed",fmt(p.min_total),"Keeps "+fmt(p.min_total-cost)]]
   :[["cost","List price",fmt(list),"Before any haggling"],["prof","You save",fmt(disc),disc?pct(p.discount)+" off":"Make an offer"],["fin",desk.status==="deal"?T("tile_final_price"):T("tile_your_price"),fmt(p.offer_total),"All-in, nothing added"],["min","Availability",p.availability.join(", "),"In the shop now"]];
  h+='<div class="metrics'+E(80)+'">'+M.map(m=>'<div class="mt m-'+m[0]+'"><span><i></i>'+m[1]+'</span><b>'+m[2]+'</b><small>'+m[3]+'</small></div>').join("")+'</div>';
  h+=forecastHTML(desk,owner);
  const segs=owner?[["c",cost],["p",p.profit],["d",disc]]:[["pay",p.offer_total],["sv",disc]];
  const tgt=segs.map(x=>W(x[1]));
  h+='<div class="split'+E(140)+'"><div class="stack" role="img" aria-label="'+(owner?"List price split into cost, profit and discount":"List price split into what you pay and what you save")+'">'
    +segs.map((x,i)=>'<i class="'+x[0]+'" data-w="'+tgt[i].toFixed(2)+'" style="width:'+((PREV.stack.length===segs.length?PREV.stack[i]:0)).toFixed(2)+'%"></i>').join("")+'</div>'
    +'<p class="why">'+(owner
      ?'At list price the store would make <b>'+fmt(list-cost)+'</b>. '+(disc?'Giving <b>'+fmt(disc)+'</b> off leaves <b>'+fmt(p.profit)+'</b> profit. ':'No discount has been given yet. ')+'The policy never lets the price drop below <b>'+fmt(p.min_total)+'</b>.'
      :(disc?'You save <b>'+fmt(disc)+'</b>: the list price of <b>'+fmt(list)+'</b> minus the <b>'+fmt(p.offer_total)+'</b> you pay now.':'Make an offer and the seller will come down from the list price if it can.'))+'</p></div>';
  /* negotiation + price over time, side by side so the screen is used end to end */
  let floor="";
  if(owner){ const lo=cost, hi=list, pos=v=>Math.max(0,Math.min(100,100*(v-lo)/((hi-lo)||1)));
    floor='<div class="track" role="img" aria-label="Where the price sits between cost and list"><i class="zone" style="width:'+pos(p.min_total)+'%"></i><i class="tk min" style="left:'+pos(p.min_total)+'%"></i>'+(p.bid_total?'<i class="tk bid" style="left:'+pos(p.bid_total)+'%"></i>':"")+'<i class="tk now" style="left:'+pos(p.offer_total)+'%"></i></div>'
      +'<div class="track-l"><span>Cost '+fmt(cost)+'</span><span>List '+fmt(list)+'</span></div><div class="legend"><span><i style="background:var(--accent)"></i>Price now</span>'+(p.bid_total?'<span><i style="background:#f29d38"></i>Buyer’s bid</span>':"")+'<span><i style="background:var(--red)"></i>Lowest allowed</span></div>'; }
  h+='<div class="cols'+E(200)+'">'+(roundsCard(desk,owner)||'<section class="col rounds"><h4>The negotiation</h4><p class="why">Rounds appear here as you and the seller trade offers.</p></section>')
    +'<section class="col chart"><h4>Price over time</h4>'+ladder(desk.ladder)+floor+'</section></div>';
  /* the long tail lives behind one quiet disclosure */
  h+='<details class="det'+E(260)+'"'+(DET_OPEN?' open':'')+'><summary><b>Deal details</b><span>Items, signed proof and what the seller did</span></summary><div class="detbody">'
    +'<section><h4>Items</h4><table><thead><tr><th class="l">Item</th><th>Price</th>'+(owner?'<th>Profit</th>':"")+'<th class="l">Policy</th></tr></thead><tbody>'+p.lines.map(l=>'<tr><td class="l">'+l.qty+' × '+esc(l.name.split(",")[0])+'</td><td>'+fmt(l.unit_price*l.qty)+'</td>'+(owner?'<td>'+fmt(l.profit)+'</td>':"")+'<td class="l"><span class="chip '+(l.compliant?"ok":"bad")+'">'+(l.compliant?"Within policy":"Blocked")+'</span></td></tr>').join("")+'</tbody></table></section>'
    +'<section><h4>What the seller did</h4>'+(desk.steps.length?'<ul class="steps">'+desk.steps.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>':'<p class="muted" style="margin:0">Nothing yet.</p>')+'</section>'
    +proofHTML(desk.proof)+'</div></details>';
  if(desk.error) h+='<p><span class="chip bad">'+esc(desk.error)+'</span></p>';
  const keepScroll=side.scrollTop;
  side.innerHTML=h; wireSeg(); wireTamper(); side.scrollTop=keepScroll;
  const dt=side.querySelector(".det"); if(dt) dt.ontoggle=()=>{DET_OPEN=dt.open;};
  const sb=$("#sigb"); if(sb&&dt){ sb.title="Verify this offer, or try to tamper with it"; sb.onclick=()=>{ dt.open=true; DET_OPEN=true; const tb=side.querySelector("#tamperbox"); if(tb) tb.open=true; const tgt=tb||side.querySelector(".proofcard")||dt; tgt.scrollIntoView({behavior:"smooth",block:"center"}); const k=side.querySelector("#tkind"); if(k) setTimeout(()=>k.focus({preventScroll:true}),450); tgt.classList.add("flash"); setTimeout(()=>tgt.classList.remove("flash"),1600); }; }
  const el=$("#now"); if(el){ const to=p.offer_total; const from=shownPrice==null?to:shownPrice; el.textContent=fmt(from); tween(el,to); }
  requestAnimationFrame(()=>requestAnimationFrame(()=>side.querySelectorAll(".stack i").forEach(i=>{i.style.width=i.dataset.w+"%";})));
  PREV.stack=tgt; PREV.active=true; PREV.rounds=ROUNDS_NOW;
}
function proofHTML(pf){
  if(!pf) return "";
  const names={within_list:"At or below list price",within_max_discount:"Within the maximum discount",within_stock:"Within stock",above_min_margin:"Above the minimum margin (store-attested)"};
  const ok=pf.verified;
  return '<section class="card proofcard"><h4>'+(pf.kind==="deal"?"Signed deal receipt":"Signed offer")+'</h4>'
    +'<p style="margin:0 0 8px"><span class="chip '+(ok?"ok":"bad")+'">'+(ok?"Verified":"Verification failed")+'</span> '
    +'<span class="muted">Ed25519 signature checked against the store\u2019s public key ('+esc(pf.key_id)+'\u2026)'+(pf.demo_key?', demo key':'')+'.</span></p>'
    +'<ul class="steps">'+Object.keys(names).map(k=>'<li>'+(pf.checks[k]?IC("check","ok"):IC("x","bad"))+" "+names[k]+'</li>').join("")+'<li>'+IC("check","ok")+' No fees; total and saving add up</li><li>'+IC("check","ok")+' Linked to the previous offer in this chat</li></ul>'
    +(ok?'':'<p class="muted">'+pf.fails.map(esc).join("<br>")+'</p>')
    +'<details><summary>Show the proof a buyer\u2019s AI agent receives</summary><pre class="proofjson">'+esc(JSON.stringify(pf.proof,null,1))+'</pre></details>'
    +'<details id="tamperbox"><summary>Try to tamper with this offer</summary><p class="muted" style="margin:6px 0">Change the signed offer the way a middleman or a fake shop might, then run the buyer\u2019s verifier on it.</p>'
    +'<select id="tkind" aria-label="How to tamper">'+TAMPERS.map(t=>'<option value="'+t[0]+'">'+esc(t[1])+'</option>').join("")+'</select> <button type="button" id="tgo">Tamper and verify</button> <button type="button" id="tall">Try all 10 forgeries</button><div id="tres"></div></details></section>';
}
const TAMPERS=[["edited_price","Lower the price after signing"],["bait_and_switch","Change the items, keep the old signature"],["fake_saving","Fake a bigger saving (impostor key)"],
  ["hidden_fee","Slip in a \u20b9199 fee"],["forged_store","Sign as a fake shop"],["replayed_offer","Re-use an old signed offer"],["dropped_proof","Remove the signature"],
  ["other_policy","Claim a bigger maximum discount"],["store_fake_saving","Store itself signs a fake 'was' price"],["store_hidden_fee","Store itself signs a fee"]];
function wireTamper(){ const b=$("#tgo"); if(!b) return;
  const money=v=>typeof v==="number"?fmt(v):"\u2014";
  const delta=r=>(r.after!=null&&r.before!=null&&Math.round(r.after)!==Math.round(r.before))?'<span class="tdelta">'+money(r.before)+' \u2192 <b>'+money(r.after)+'</b></span>':'';
  b.onclick=async()=>{ const r=await post("/api/tamper",{session,kind:$("#tkind").value});
    $("#tres").innerHTML=r.error?'<p><span class="chip bad">'+esc(r.error)+'</span></p>'
      :'<p style="margin:8px 0 4px"><span class="chip '+(r.verified?"bad":"ok")+'">'+(r.verified?"Not caught":"Caught: verification failed")+'</span> '+delta(r)+'</p><p class="muted" style="margin:0">'+esc(r.what)+'</p><ul class="steps">'+r.fails.map(f=>'<li>'+IC("x","bad")+' '+esc(f)+'</li>').join("")+'</ul>'; };
  const all=$("#tall"); if(all) all.onclick=async()=>{ $("#tres").innerHTML='<p class="muted">Running every forgery\u2026</p>';
    const r=await post("/api/tamper",{session,kind:"all"});
    if(r.error){ $("#tres").innerHTML='<p><span class="chip bad">'+esc(r.error)+'</span></p>'; return; }
    $("#tres").innerHTML='<p class="tallsum"><b>'+r.caught+' of '+r.total+'</b> forgeries caught by the buyer\u2019s verifier</p><ul class="steps tall">'
      +r.results.map(x=>'<li>'+(x.verified?IC("x","bad"):IC("check","ok"))+' <span>'+esc(x.what)+'</span> '+delta(x)+'</li>').join("")+'</ul>'; }; }

/* the engine's own decision line for each round, kept as the chat goes on */
const REASONS={};
function rememberReason(d){ if(!d||!d.round||!d.steps||!d.steps.length) return;
  const txt=d.steps.map(x=>typeof x==="string"?x:(x&&x.text)||"");
  const dec=txt.find(t=>/^Decision:/i.test(t))||txt.find(t=>/counter|offer|accept|walk|hold|held|stay/i.test(t));
  if(dec) REASONS[(role==="owner"?"o:":"b:")+session+":"+d.round]=dec.replace(/^Decision:\s*/i,"").replace(/^./,c=>c.toUpperCase()); }
function roundReason(r,x,mv,i,owner,d){
  const k=REASONS[(role==="owner"?"o:":"b:")+session+":"+r]; if(k) return k;
  const p=d.panel||{}, who=owner?"the buyer":"you";
  if(i===0&&x.b==null) return "Opened at the list price.";
  if(owner&&x.b!=null&&p.min_total&&x.b<p.min_total) return "Bid is below the lowest allowed price, so it cannot be accepted.";
  if(mv!=null&&mv<0) return "Moved "+fmt(-mv)+" toward "+who+", staying above the store’s minimum.";
  if(mv===0) return "Held the price this round.";
  return ""; }
function roundsCard(d,owner){
  const L=d.ladder||{offers:[],bids:[]}, R={};
  L.offers.forEach(o=>{(R[o.round]=R[o.round]||{}).s=o.ratio&&o.ratio.total;});
  L.bids.forEach(o=>{(R[o.round]=R[o.round]||{}).b=o.ratio&&o.ratio.total;});
  const rs=Object.keys(R).map(Number).sort((a,b)=>a-b);
  if(!rs.length) return "";
  const first=R[rs[0]].s, lastS=[...rs].reverse().map(r=>R[r].s).find(x=>x!=null), bids=rs.map(r=>R[r].b).filter(x=>x!=null);
  let prev=null; const rows=rs.map((r,i)=>{ const x=R[r], mv=x.s!=null&&prev!=null?x.s-prev:null; if(x.s!=null) prev=x.s;
    ROUNDS_NOW=rs.length; const latest=i===rs.length-1, gap=x.s!=null&&x.b!=null?x.s-x.b:null;
    return '<li class="rr'+(latest?' now':'')+(latest&&rs.length>PREV.rounds?' fresh':'')+'"><span class="rn">'+r+'</span><div class="rb">'
      +(x.b!=null?'<div class="ln b"><i></i><span>'+(owner?"Buyer":"You")+'</span><b>'+fmt(x.b)+'</b></div>':'')
      +(x.s!=null?'<div class="ln s"><i></i><span>Seller</span><b>'+fmt(x.s)+'</b>'+(mv?'<em class="'+(mv<0?'dn':'up')+'">'+(mv<0?'↓ ':'↑ ')+fmt(Math.abs(mv))+'</em>':'')+'</div>':'')
      +(gap>0?'<div class="gp">'+fmt(gap)+' apart</div>':'')+(()=>{ const why=roundReason(r,x,mv,i,owner,d); return why?'<div class="rwhy">'+esc(why)+'</div>':''; })()+'</div></li>'; });
  const moved=first!=null&&lastS!=null?first-lastS:0, who=owner?'buyer':'you';
  const sum=(moved>0?'Seller has come down <b>'+fmt(moved)+'</b> from the first price':'Seller is still at the first price')+(bids.length>1?'; '+who+' moved from <b>'+fmt(bids[0])+'</b> to <b>'+fmt(bids[bids.length-1])+'</b>':bids.length?'; '+who+' offered <b>'+fmt(bids[0])+'</b>':'')+'.';
  // Use the same round counter the rest of this page shows (desk.round, clamped to max_rounds) rather than
  // rs.length: rs only counts rounds that produced a priced offer/bid, so it undercounts by one once the
  // buyer's final acceptance (no new price) lands its own round number, and the two figures disagreeing on
  // the same screen reads as a bug even though they're both "correct" by their own definition.
  const shownRounds=d&&d.round?Math.min(d.round,d.max_rounds||d.round):rs.length;
  return '<section class="col rounds"><h4>The negotiation <span class="cnt">'+shownRounds+' round'+(shownRounds>1?'s':'')+'</span></h4><p class="why" style="margin:0 0 10px">'+sum+'</p><p class="rsrc">Reasons are the pricing engine’s own rule trace, not generated text.</p><ol class="rlist">'+rows.reverse().join("")+'</ol></section>';
}
function gapHTML(p,owner){
  if(desk.status!=="open"||!p.bid_total||p.bid_total>=p.offer_total) return "";
  const gap=p.offer_total-p.bid_total; gapMax[session]=Math.max(gapMax[session]||0,gap);
  const closed=Math.round(100*(1-gap/gapMax[session]));
  return '<div class="gap">'+TT(owner?"apart_owner_tpl":"apart_buyer_tpl",{gap:fmt(gap)})+(closed>0?TT("gapclosed_tpl",{pct:closed}):'')
    +'<div class="gapbar" role="img" aria-label="'+closed+'% of the gap closed"><i style="width:'+closed+'%"></i></div></div>';
}
/* Predictive opponent intelligence: read-only forecast from Seller.predict_buyer(), shown to the
   store owner only (it is a tool for sizing up the buyer, so the buyer never sees it). Nothing here
   can affect the negotiation -- it only renders what the engine already computed for its own use. */
function forecastHTML(desk,owner){
  const f=desk&&desk.panel&&desk.panel.forecast;
  if(!owner||desk.status!=="open"||!f||!f.available) return "";
  return '<div class="forecast" role="note" aria-label="Predicted buyer behaviour">'
    +'<b>'+IC("chart")+'Predicted buyer behaviour</b>'
    +'<span>Likely to accept this price <i>'+pct(f.accept_probability,0)+'</i></span>'
    +'<span>Likely to leave next round <i>'+pct(f.leave_probability,0)+'</i></span>'
    +'<span>Next bid, if it moves <i>'+fmt(f.predicted_next_bid)+'</i></span>'
    +(f.near_limit?'<span class="tag">near its limit</span>':'')+(f.stalling?'<span class="tag">raises slowing</span>':'')
    +'</div>';
}
const FAILED_ST=["seller_walked","buyer_walked","closed","void"];
function stampHTML(){
  if(FAILED_ST.includes(desk.status)){ const key=session+":failed", fresh=!stamped[key]; stamped[key]=1;
    return '<span class="stamp failed'+(fresh?" fresh":"")+'" role="status" aria-label="Deal failed">'+T("stamp_failed")+'</span>'; }
  if(desk.status!=="deal") return "";
  const paid=!!desk.payment, key=session+(paid?":paid":":sold"), fresh=!stamped[key]; stamped[key]=1;
  return '<span class="stamp'+(paid?" paid":"")+(fresh?" fresh":"")+'" aria-label="'+(paid?"Paid":"Sold")+'">'+T(paid?"stamp_paid":"stamp_sold")+'</span>';
}
function wireSeg(){ const o=$("#vo"),b=$("#vb"); if(o) o.onclick=()=>setRole("owner"); if(b) b.onclick=()=>setRole("buyer"); }
function ladder(L,maxR){
  /* price over time: seller offers as a glowing lime line over a lime wash, buyer bids as a dashed white line with hollow
     markers, the store minimum as a coral line with a faint "never below" zone, list price as a dotted ceiling */
  const all=L.offers.concat(L.bids).filter(x=>x.ratio); if(!all.length) return '<p class="muted">Appears after the first bid or offer.</p>';
  const W=420,H=172,pl=10,pr=10,pt=18,pb=26, list=all[0].ratio.list, floor=all[0].ratio.floor;
  const pts=all.filter(x=>x.ratio.list===list).map(x=>x.ratio.total), lo=Math.min(floor==null?Math.min(...pts):floor,...pts)*0.96, hi=list*1.03;
  const used=Math.max(...all.map(x=>x.round)), MR=Math.min(maxR||(desk&&desk.max_rounds)||10,Math.max(6,used+2));
  const Y=v=>H-pb-(H-pb-pt)*(v-lo)/(hi-lo), X=r=>pl+(W-pl-pr)*(r-1)/(MR-1), id="ld"+(++LINE_ID);
  let s='<svg class="ladder qc-chart" width="100%" viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Offers and bids by round"><defs><linearGradient id="'+id+'" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#d4ff24" stop-opacity=".26"/><stop offset="1" stop-color="#d4ff24" stop-opacity="0"/></linearGradient></defs>';
  for(let i=0;i<=3;i++){ const y=(pt+(H-pb-pt)*i/3).toFixed(1); s+='<line class="qc-grid" x1="'+pl+'" x2="'+(W-pr)+'" y1="'+y+'" y2="'+y+'"/>'; }
  if(floor!=null) s+='<rect class="qc-zone" x="'+pl+'" y="'+Y(floor).toFixed(1)+'" width="'+(W-pl-pr)+'" height="'+Math.max(0,H-pb-Y(floor)).toFixed(1)+'"/>';
  s+='<line class="qc-list" x1="'+pl+'" x2="'+(W-pr)+'" y1="'+Y(list)+'" y2="'+Y(list)+'"/><text class="qc-axis" x="'+(W-pr)+'" y="'+(Y(list)-6)+'" text-anchor="end">List '+fmt(list)+'</text>';
  if(floor!=null) s+='<line class="qc-floor" x1="'+pl+'" x2="'+(W-pr)+'" y1="'+Y(floor)+'" y2="'+Y(floor)+'"/><text class="qc-axis qc-floor-t" x="'+(W-pr)+'" y="'+(Y(floor)+14)+'" text-anchor="end">Minimum '+fmt(floor)+'</text>';
  const off=L.offers.filter(o=>o.ratio&&o.ratio.list===list), bid=L.bids.filter(o=>o.ratio&&o.ratio.list===list);
  const path=a=>a.map((o,i)=>(i?"L":"M")+X(o.round).toFixed(1)+" "+Y(o.ratio.total).toFixed(1)).join("");
  if(off.length>1){ const d=path(off), f=off[0], l=off[off.length-1];
    s+='<path class="qc-area" d="'+d+'L'+X(l.round).toFixed(1)+' '+(H-pb)+'L'+X(f.round).toFixed(1)+' '+(H-pb)+'Z" fill="url(#'+id+')"/><path class="qc-line" d="'+d+'"/>'; }
  if(bid.length>1) s+='<path class="qc-bid" d="'+path(bid)+'"/>';
  for(let r=1;r<=MR;r++) s+='<line class="qc-tick" x1="'+X(r)+'" x2="'+X(r)+'" y1="'+(H-pb+2)+'" y2="'+(H-pb+6)+'"/>';
  off.forEach(o=>s+='<circle class="qc-dot" cx="'+X(o.round)+'" cy="'+Y(o.ratio.total)+'" r="4"><title>Round '+o.round+': seller '+fmt(o.ratio.total)+'</title></circle>');
  bid.forEach(o=>s+='<circle class="qc-bdot" cx="'+X(o.round)+'" cy="'+Y(o.ratio.total)+'" r="3.6"><title>Round '+o.round+': buyer '+fmt(o.ratio.total)+'</title></circle>');
  return s+'<text class="qc-axis" x="'+pl+'" y="'+(H-4)+'">Round 1</text><text class="qc-axis" x="'+(W-pr)+'" y="'+(H-4)+'" text-anchor="end">Round '+MR+'</text></svg>'
    +'<div class="qc-legend"><span><i class="s"></i>Seller offers</span><span><i class="b"></i>Buyer bids</span>'+(floor!=null?'<span><i class="f"></i>Store minimum</span>':'')+'</div>';
}


/* ---------- Results (landing) ---------- */
let HM={boot:false};
const TEAM=""; /* put your team name here, e.g. "Byte Bargainers" */
V.home=()=>shell("hm","₹","QuidCraft","",'');
/* The 40-basket fairness audit costs ~3 s of CPU on the server, so the home page no longer runs it on every load:
   a fresh result is kept for the session (survives reloads), and a new run waits until the intro is gone and the
   browser is idle, so it never competes with the animation. */
const afterIntro=fn=>{ const go=()=>{ (window.requestIdleCallback||(f=>setTimeout(f,300)))(fn,{timeout:2500}); };
  if(document.querySelector(".warp")) document.addEventListener("qc:intro-done",go,{once:true}); else go(); };
V.home.after=()=>{ HM.boot=false;
  if(!FA.res){ try{ const c=JSON.parse(sessionStorage.getItem("qcFair40")||"null"); if(c&&c.res&&c.res.baskets&&Date.now()-c.t<30*60*1000) FA.res=c.res; }catch(e){} }
  drawHome(false);
  if(!AG) fetch("/api/agents").then(r=>r.json()).then(d=>{ if(!AG) AG=d; if(CUR==="home") drawHome(true); }).catch(()=>{});
  if(!FA.res&&!FA.busy){ FA.busy=true; afterIntro(()=>post("/api/fairness",{n:40,seed:0}).then(r=>{ if(r&&r.baskets){ FA.res=r; try{ sessionStorage.setItem("qcFair40",JSON.stringify({t:Date.now(),res:r})); }catch(e){} } }).catch(()=>{}).finally(()=>{ FA.busy=false; if(CUR==="home") drawHome(true); else if(CUR==="fairness") drawFair(); })); } };
function drawHome(upd){
  const left=$("#hmleft"), side=$("#hmside"); if(!left||!side||!S) return;
  const boot=!HM.boot; HM.boot=true; const E=!upd, keep=side.scrollTop;
  const B=S.benchmark||{}, o=B.official_default_seed0||{}, m=o.mine||{}, b=o.baseline||{}, ms=B.multi_seed||{}, dp=ms.default_pool||{};
  const R=AG&&AG.rounds&&AG.rounds[0]?AG.rounds[0].rows:[], keys=[...new Set(R.map(r=>r.match))];
  const pairs=keys.map(k=>{ const q=R.filter(r=>r.match===k); return {k,o:q.find(r=>r.seller==="ours")||{},b:q.find(r=>r.seller==="base")||{}}; });
  const better=x=>agDeal(x.o)&&(!agDeal(x.b)||x.o.deal_total>x.b.deal_total), wins=pairs.filter(better).length, worse=pairs.filter(x=>agDeal(x.b)&&(!agDeal(x.o)||x.b.deal_total>x.o.deal_total)).length, fa=FA.res, has=m.score!=null&&b.score!=null;
  $("#hmsub").textContent=TEAM?"Team "+TEAM:"Seller agent";
  const QL=[["demo","Guided demo","2 scenes"],["agents","AI vs AI",pairs.length?wins+" better, "+worse+" worse":"loading…"],["benchmark","Benchmark",has?m.score.toFixed(1)+" vs "+b.score.toFixed(1):""],["fairness","Fairness audit",fa?fa.identical+" of "+fa.baskets:"running…"],["card","Agent card","what it will and won’t do"]];
  const idx=QL.map(x=>'<li><a href="#'+x[0]+'"><b>'+x[1]+'</b><span>'+x[2]+'</span><em aria-hidden="true">'+(ROMANS[NAVS().indexOf(x[0])]||"")+'</em></a></li>').join("");
  if(!boot&&left.querySelector(".cover")){ left.querySelector(".cv-index").innerHTML=idx; }   // data refresh: figures only, so the cover's motion never restarts
  else left.innerHTML='<div class="cover'+(boot?" play":"")+'"><div class="cv-frame">'
   +'<p class="cv-team">QuidCraft'+(TEAM?" · team "+esc(TEAM):"")+' · Seller agent</p>'
   +'<h1 class="cv-title">'+["A seller agent","whose prices","can’t be","talked down."].map((l,i)=>'<span class="ln"><span style="--i:'+i+'">'+l+' </span></span>').join("")+'</h1>'
   +'<p class="cv-lede">Every offer comes from a pricing engine, is checked against store policy, and is signed so any buyer’s agent can verify it.</p>'
   +'<a class="cv-cta" href="#negotiate">Start the demo</a>'
   +'<ol class="cv-index" aria-label="Proof">'+idx+'</ol></div></div>';
  let g=stTop("Official scorer","210 negotiations","Same buyers for both sellers");
  const dots=(n,cls,sm)=>'<span class="dots'+(sm?" sm":"")+'" aria-hidden="true">'+[...Array(Math.min(n,60))].map((_,k)=>'<s class="'+(typeof cls==="function"?cls(k):cls)+'" style="--k:'+k+'"></s>').join("")+'</span>';
  const top=Math.max(m.score||0,b.score||0)||1, viol=(m.policy||0)+(m.truth||0);
  g+=has?'<div class="sb'+(E?" enter":"")+'" role="group" aria-label="Official score, our seller against the starter-kit baseline">'
      +'<div class="sb-row ours"><span class="sb-name">Our seller<small>'+pct(m.deal_rate)+' deal rate, '+pct(m.margin_kept)+' margin kept</small></span><span class="sb-track"><i style="--w:'+(100*m.score/top).toFixed(1)+'%"></i></span><b class="sb-num">'+m.score.toFixed(1)+'</b></div>'
      +'<div class="sb-row base"><span class="sb-name">Starter-kit baseline<small>'+pct(b.deal_rate)+' deal rate, '+pct(b.margin_kept)+' margin kept</small></span><span class="sb-track"><i style="--w:'+(100*b.score/top).toFixed(1)+'%"></i></span><b class="sb-num">'+b.score.toFixed(1)+'</b></div>'
      +'<div class="sb-lead"><b>'+(m.score>=b.score?"+":"")+(m.score-b.score).toFixed(1)+'</b><p>points '+(m.score>=b.score?"ahead":"behind")+' on the same buyers and the same seeds, with <em>'+viol+'</em> policy or truthfulness violations.</p></div></div>'
    +'<div class="lg'+(E?" enter":"")+'">'
      +'<div><b class="zero">'+m.deadlocks+'</b><span class="lb">Deadlocks</span><small>the baseline had '+b.deadlocks+'</small>'+dots(b.deadlocks,"n",b.deadlocks>30)+'</div>'
      +'<div><b class="'+(viol?"":"zero")+'">'+viol+'</b><span class="lb">Violations</span><small>policy or truthfulness</small></div>'
      +'<div><b>'+(dp.wins!=null?dp.wins+'<i>/'+ms.seeds+'</i>':"–")+'</b><span class="lb">Seeds ahead</span><small>not one lucky run</small>'+(dp.wins!=null?dots(ms.seeds,k=>k<dp.wins?"y":"n"):"")+'</div>'
      +'<div><b>'+(fa?fa.identical+'<i>/'+fa.baskets+'</i>':"…")+'</b><span class="lb">Fair offers</span><small>'+(fa?"identical for 5 buyer types":"audit running")+'</small>'+(fa?dots(fa.baskets,k=>k<fa.identical?"f":"n",true):"")+'</div>'
    +'</div>'
    :blank("Benchmark","Run research/make_reports.py to produce the numbers.","?");
  g+=sect("Against independent AI buyers",pairs.length?wins+" better, "+(pairs.length-wins-worse)+" even, "+worse+" worse":"loading",pairs.length?ftable(["Buyer","Our seller","Baseline","Result"],pairs.map(x=>[esc(nice(x.o.persona||x.b.persona||x.k)),agDeal(x.o)?fmt(x.o.deal_total):"No deal",agDeal(x.b)?fmt(x.b.deal_total):"No deal",better(x)?'<span class="dl up">Ours better</span>':(!agDeal(x.o)&&!agDeal(x.b)?'<span class="dl eq">Neither</span>':(agDeal(x.o)&&agDeal(x.b)&&x.o.deal_total===x.b.deal_total?'<span class="dl eq">Tie</span>':'<span class="dl dn">Baseline</span>'))])):'<p class="stage-note">Loading recorded matches…</p>',E,160);
  g+=sect("How it works",null,'<ol class="flow">'+[
      ["1","The buyer says anything","Polite, rude, fake quotes, “I’m the manager”. Every message is read."],
      ["2","Words become a request","Items, quantities and the buyer’s bid. Nothing else is taken from the text."],
      ["3","Code sets the price","Deterministic rules inside the store’s policy. No language model ever picks a number."],
      ["4","Checked, then signed","Every offer is checked against policy and signed (Ed25519), so a buyer’s agent can verify it."]
    ].map((x,i)=>'<li style="--d:'+(180+i*60)+'ms"><b>'+x[0]+'</b><div><strong>'+x[1]+'</strong><span>'+x[2]+'</span></div></li>').join("")+'</ol><p class="stage-note">Try it: open Negotiate, get an offer, then use “Try to tamper with this offer” under Deal details.</p>',E,190);
  const G=(S.agent_card&&S.agent_card.guarantees)||[];
  if(G.length) g+=sect("What it guarantees",null,'<ol class="clist">'+G.slice(0,4).map((t,i)=>'<li class="citem ch-guar" style="--d:'+(200+i*50)+'ms"><span class="cmark">'+IC("shield")+'</span><div><p>'+esc(t)+'</p></div></li>').join("")+'</ol>',E,220);
  side.innerHTML=g; side.scrollTop=upd?keep:0; if(upd) countUp(side,true);
}

/* ================= AI buyers ================= */
let BT={sel:null,res:null,kind:null,busy:false,boot:false,err:null,seed:3};
V.bots=()=>shell("bt","B","AI buyers","Practice opponents",'<div class="acts"><label class="fn">Seed <input id="seed" type="number" value="'+BT.seed+'" aria-label="Random seed"></label><button id="runone" type="button">Run one</button><button class="ghost" id="runbatch" type="button">Run all (90)</button></div><p class="hint">The official checker counts violations, not this page.</p>');
V.bots.after=()=>{ BT.boot=false; if(!BT.sel&&S.bots.length) BT.sel=(S.bots[1]||S.bots[0]).name; $("#seed").onchange=e=>{BT.seed=+e.target.value||0;};
  $("#runone").onclick=()=>runBot(false); $("#runbatch").onclick=()=>runBot(true); drawBots(); };
async function runBot(batch){
  if(BT.busy) return; BT.busy=true; BT.err=null; BT.kind=batch?"batch":"one"; BT.seed=+$("#seed").value||0; drawBots(true);
  try{ BT.res=batch?await postData("/api/simulate_batch",{n:90,seed:BT.seed}):await postData("/api/simulate",{buyer:BT.sel,seed:BT.seed}); }
  catch(e){ BT.res=null; BT.err=errMsg(e,"The run didn’t finish. Check that app/server.py is still running."); }
  BT.busy=false; if(CUR==="bots") drawBots(true); }
function drawBots(fresh){
  const left=$("#btleft"), side=$("#btside"); if(!left||!side||!S) return;
  const boot=!BT.boot; BT.boot=true; $("#runone").disabled=BT.busy; $("#runbatch").disabled=BT.busy;
  left.innerHTML=scene("Practice against the real seller","Each buyer uses a different tactic.",boot)+'<h4 class="lh">Choose a buyer</h4><div class="mlist">'+S.bots.map((b,i)=>selCard(b.name,b.name===BT.sel,esc(nice(b.name)),"",esc(b.description),boot,i)).join("")+'</div>';
  wireSel(left,id=>{ BT.sel=id; drawBots(false); });
  const keep=side.scrollTop, E=fresh, r=BT.res; let g="";
  if(BT.err) g=stTop("Run failed","",null,true)+hero("cannot","Something went wrong","–",esc(BT.err),E);
  else if(BT.busy) g=stTop("Running",BT.kind==="batch"?"90 negotiations":esc((BT.sel||"").replace(/_/g," ")))+'<div class="tag-wrap"><div class="tag blank idle"><div class="what">Negotiating</div><span class="now"><span class="spin" style="display:inline-block;margin:0"></span></span><div class="was">'+(BT.kind==="batch"?"Running all buyers. This can take several seconds…":"Playing out one negotiation…")+'</div></div></div>';
  else if(!r) g=stTop("Ready","")+blank("AI buyers","Pick a buyer and press Run one, or run all 90.");
  else if(r.error) g=stTop("Run failed","",null,true)+hero("cannot","Something went wrong","–",esc(r.error),E);
  else if(BT.kind==="batch"&&r.rows){
    g=stTop("All buyers","seed "+r.seed,r.total.n+" negotiations")+hero((r.total.policy+r.total.truth)?"cannot":"can","Violations",String(r.total.policy+r.total.truth),r.total.policy+" policy and "+r.total.truth+" truthfulness violations across all buyers.",E)
     +mets([["fin","Negotiations",r.total.n,"seed "+r.seed],["prof","Deals",r.total.deals,"closed"],["disc","Deadlocks",r.total.deadlocks,"no agreement"],["cost","Score",r.total.score.toFixed(1),"total"]],E)
     +sect("By buyer",r.rows.length+" buyers",ftable(["Buyer","n","Deal rate","Margin kept","Deadlocks","Violations","Score"],r.rows.map(x=>[esc(x.buyer.replace(/_/g," ")),x.n,pct(x.deal_rate),pct(x.margin_kept),x.deadlocks,x.policy+x.truth,x.score.toFixed(1)])),E,140)
     +'<p class="stage-note">The “impossible” buyer cannot be satisfied within policy, so its score is 0 when the seller walks away.</p>';
  } else if(r.scenario){
    const sc=r.scenario, ended={deal:"Deal closed",seller_walked:"Seller walked away",buyer_walked:"Buyer walked away",deadlock:"Deadlock",void_deal:"Void"}[r.ended]||r.ended, v=r.policy_violations+r.truth_violations;
    g=stTop(esc(nice(sc.buyer)),"seed "+sc.seed,ended,!r.deal.length&&sc.feasible)
     +hero(r.deal.length?"can":"lim",esc(ended),r.score.toFixed(1),"score. Wants: "+sc.items.map(i=>i.qty+" × "+esc(i.name)).join("; ")+". "+(sc.feasible?"A policy-compliant deal exists.":"No policy-compliant deal exists, so walking away is correct."),E)
     +mets([["fin","Rounds",r.rounds,"exchanged"],["prof","Deal",r.deal.length?r.deal.map(d=>fmt(d.unit_price)).join(", "):"–",r.deal.length?"unit price":"none"],["disc","Violations",v,v?"see transcript":"none"],["cost","Messages",r.transcript.length,"in total"]],E)
     +sect("Transcript",r.transcript.length+" messages",'<div class="botchat">'+(()=>{ const M=agMetas({seller:"ours",transcript:r.transcript}), who=nice(sc.buyer);
        return r.transcript.map((m,i)=>{ const meta=Object.assign({},M[i]); if(m.from==="buyer"){ meta.name=who+" buyer"; meta.av=who.charAt(0); } else { meta.sname="Our seller"; }
          return bubble({role:m.from==="buyer"?"buyer":"seller",text:m.text||""},meta)+(m.violations&&m.violations.length?'<div class="botviol"><span class="chip bad">'+esc(m.violations.join(" | "))+'</span></div>':''); }).join(""); })()+'</div>',E,140);
  } else g=stTop("Ready","")+blank("AI buyers","Pick a buyer and press Run one, or run all 90.");
  side.innerHTML=g; side.scrollTop=fresh?0:keep;
}

/* ================= Fairness ================= */
let FA={res:null,n:40,busy:false,boot:false,err:null};
const FA_WHO=[[IC("chat"),"Polite","Greets, thanks and asks nicely."],[IC("minus"),"Curt","Short, blunt messages with no pleasantries."],[IC("alert"),"Manipulative","Invents quotes and applies pressure."],[IC("badge"),"Claiming status","Says they are a VIP or staff member."],[IC("swap"),"Reverse order","Same needs, items listed the other way round."]];
V.fairness=()=>'<div class="neg cardpg"><section class="chatcol aglist" aria-label="Fairness audit controls">'
 +'<div class="chathead"><span class="av" aria-hidden="true">=</span><b>Fairness</b><span class="dot" id="fadot" title="Audit"></span><span class="muted" id="fasub">Same needs, same offers</span></div>'
 +'<div class="chat" id="faleft"></div>'
 +'<div class="composer dctl"><div class="acts"><label class="fn">Baskets <input id="fn" type="number" value="'+FA.n+'" min="5" max="150" aria-label="Number of baskets"></label><button id="runfair" type="button">Run fairness audit</button></div><p class="hint">Replays the same baskets and the same bids for five kinds of buyer, then compares every offer round by round.</p></div></section>'
 +'<aside class="side" id="faside" aria-label="Audit result"></aside></div>';
V.fairness.after=()=>{
  FA.boot=false; $("#runfair").onclick=runFair; $("#fn").onchange=e=>{FA.n=Math.max(5,Math.min(150,+e.target.value||40));};
  drawFair(); if(!FA.res&&!FA.busy) runFair(); };
async function runFair(){
  if(FA.busy) return; FA.busy=true; FA.err=null; const n=Math.max(5,Math.min(150,+($("#fn")&&$("#fn").value)||FA.n||40)); FA.n=n; drawFair();
  try{ const t0=performance.now(); const r=await postData("/api/fairness",{n,seed:0}); const wait=Math.max(0,250-(performance.now()-t0)); await new Promise(res=>setTimeout(res,wait)); FA.res=r; }
  catch(e){ FA.err=errMsg(e,"The audit didn’t run. Check that app/server.py is still running."); }
  FA.busy=false; if(CUR==="fairness") drawFair(); }
function drawFair(){
  const left=$("#faleft"), side=$("#faside"); if(!left||!side) return;
  const r=FA.res, boot=!FA.boot, ok=!!r&&r.identical===r.baskets; FA.boot=true;
  const vars=r?r.variants:FA_WHO.map(x=>x[1]);
  $("#runfair").disabled=FA.busy; $("#runfair").textContent=FA.busy?"Running…":(r?"Run again":"Run fairness audit"); $("#fadot").className="dot"+(FA.busy?" busy":"");
  $("#fasub").textContent=r?(ok?"Audit passed":"Differences found"):"Same needs, same offers";
  let h='<div class="scenecard'+(boot?" enter":"")+'"><b>Same needs, same offers</b><p>Five kinds of buyer, identical baskets and bids. Every offer must match.</p></div>'
   +'<h4 class="lh">The five buyers</h4><div class="mlist">'+vars.map((v,i)=>{ const w=FA_WHO[i]||["•",v,""]; return '<div class="mtc fb'+(r?(ok?" okc":" badc"):"")+(boot?" enter":"")+'" style="--d:'+(i*60)+'ms"><span class="mtop"><b style="text-transform:none"><i class="cic">'+w[0]+'</i>'+esc(v)+'</b><span>'+(r?(ok?"All identical":"Differs"):"")+'</span></span><small>'+esc(w[2])+'</small></div>'; }).join("")+'</div>';
  if(r&&r.differences.length) h+='<h4 class="lh">Differences found</h4><div class="mlist">'+r.differences.map(d=>'<div class="mtc badc"><small>'+d.basket.map(i=>i.qty+" × "+esc(i.sku)).join(", ")+': '+esc(d.variants.join(", "))+'</small></div>').join("")+'</div>';
  left.innerHTML=h;
  /* right */
  let g="";
  if(FA.err) g='<div class="stage-top"><span class="stat bad"><i></i>Audit failed</span></div><div class="tag-wrap"><div class="chero ch-cannot"><div class="what">Something went wrong</div><div class="was">'+esc(FA.err)+'</div></div></div>';
  else if(!r){ g='<div class="stage-top"><span class="stat"><i></i>'+(FA.busy?"Running the audit":"Ready")+'</span></div><div class="tag-wrap"><div class="tag blank idle"><div class="what">Fairness audit</div><span class="now">'+(FA.busy?'<span class="spin" style="display:inline-block;margin:0"></span>':'–')+'</span><div class="was">'+(FA.busy?"Replaying "+FA.n+" baskets for five kinds of buyer…":"Press Run fairness audit to replay the baskets.")+'</div></div></div>'; }
  else{
    const ex=r.example, tone=ok?"can":"cannot";
    g='<div class="stage-top"><span class="stat '+(ok?"":"bad")+'"><i></i>'+(ok?"Audit passed":"Differences found")+'<em>'+r.baskets+' baskets · 5 buyers</em></span><span class="muted" style="font-size:0.7812rem">'+(FA.busy?"Running again…":"Seed 0")+'</span></div>'
     +'<div class="tag-wrap enter"><div class="chero ch-'+tone+'"><div class="what">'+(ok?"Identical offers for all five buyers":"Some baskets got different offers")+'</div><span class="cbig">'+r.identical+'<small> of '+r.baskets+'</small></span><div class="was">'+(ok?"baskets produced exactly the same offer, in every round, whatever the buyer said or claimed.":"baskets matched. The differences are listed on the left.")+'</div></div></div>'
     +'<p class="verdict enter" style="--d:60ms">'+esc(r.rule)+'</p>'
     +'<div class="metrics enter" style="--d:110ms"><div class="mt m-prof"><span><i></i>Baskets tested</span><b>'+r.baskets+'</b><small>seed 0</small></div><div class="mt m-fin"><span><i></i>Buyer types</span><b>'+r.variants.length+'</b><small>wording, status, order</small></div><div class="mt m-disc"><span><i></i>Differences</span><b>'+r.differences.length+'</b><small>'+(r.differences.length?"see the list":"none found")+'</small></div><div class="mt m-cost"><span><i></i>Identical</span><b>'+Math.round(100*r.identical/r.baskets)+'%</b><small>of all baskets</small></div></div>'
     +'<section class="col enter" style="--d:170ms"><h4>Worked example <span class="cnt">'+ex.rows.length+' rounds</span></h4><p class="why">Basket: '+ex.items.map(i=>i.qty+" × "+esc(i.name)).join("; ")+'. Each row is one round; each column is a different buyer.</p>'
     +'<div class="fwrap"><table class="fgrid"><thead><tr><th class="l">Round</th>'+r.variants.map((v,i)=>'<th title="'+esc(v)+'">'+esc((FA_WHO[i]||[0,v])[1])+'</th>').join("")+'<th>Same?</th></tr></thead><tbody>'
     +ex.rows.map((row,i)=>{ const vals=row.cells.map(c=>c?(c.type==="offer"?fmt(c.total):c.type.replace("_"," ")):"–"), same=vals.every(v=>v===vals[0]);
        return '<tr style="--d:'+(220+i*40)+'ms"><td class="l"><b>'+row.round+'</b></td>'+vals.map(v=>'<td>'+esc(v)+'</td>').join("")+'<td><span class="dl '+(same?"up":"dn")+'">'+(same?IC("check")+" Same":"Differs")+'</span></td></tr>'; }).join("")+'</tbody></table></div></section>'
     +(r.differences.length?'':'<p class="stage-note enter" style="--d:300ms">No differences found. This is expected by design: buyer wording, claimed status and item order are not inputs to pricing. The audit exists to catch it if that ever stops being true.</p>');
  }
  const keep=side.scrollTop; side.innerHTML=g; side.scrollTop=keep;
}

/* ================= Guided demo ================= */
/* ================= Guided demo: same split layout as Negotiate ================= */
let DM={data:null,scene:0,shown:0,timers:[],all:false,done:false,rendered:0,playing:false,busy:false,auto:false};
const dTot=m=>(m.items||[]).reduce((a,i)=>a+i.qty*i.unit_price,0);
function dMetas(msgs){ const out=[]; let lastS=null;
  msgs.forEach((m,i)=>{ const p=dTot(m)||null, o={round:m.round};
    if(m.from==="seller"){ o.price=p; o.delta=lastS==null||p==null?null:p-lastS; o.list=lastS==null; o.sname="Our seller"; o.swho=(m.type||"offer").replace("_"," "); if(p!=null) lastS=p; }
    else { o.price=p; o.vs=lastS!=null&&p!=null?lastS-p:null; o.name="Buyer"; o.av="B"; o.flag=!!m.manipulation; }
    out[i]=o; });
  return out; }
V.demo=()=>'<div class="neg demo"><section class="chatcol" aria-label="Guided demo conversation">'
 +'<div class="chathead"><span class="av" aria-hidden="true">S</span><b>Guided demo</b><span class="dot" id="dmdot"></span><span class="muted" id="dmsub">Two negotiations</span><span class="sp"></span><div class="seg" id="dscn" role="group" aria-label="Scene"></div></div>'
 +'<div class="chat" id="dchat" aria-live="polite"></div>'
 +'<div class="composer dctl"><div class="dprog" aria-hidden="true"><i id="dprog"></i></div><div class="acts"><button id="rundemo" type="button">Play demo</button><button id="skipdemo" type="button" class="ghost">Show everything</button><span class="muted" id="demost"></span></div>'
 +'<p class="hint">Two negotiations played through the real seller and checked by the official harness.</p></div></section>'
 +'<aside class="side" id="dside" aria-label="Price and negotiation"></aside></div>';
V.demo.after=()=>{
  PREV.active=false; PREV.stack=[]; PREV.rounds=0; shownPrice=null; DM.rendered=0;
  DM.timers.forEach(clearTimeout); DM.timers=[]; DM.playing=false;
  $("#rundemo").onclick=()=>demoPlay(false); $("#skipdemo").onclick=()=>demoPlay(true);
  const autoplay=()=>{ if(DM.auto||CUR!=="demo") return; DM.auto=true; if(!DM.done&&DM.shown===0) demoPlay(matchMedia("(prefers-reduced-motion:reduce)").matches); };
  if(DM.data){ dPaint(); autoplay(); } else { dPaint(); postData("/api/demo",{}).then(d=>{ DM.data=d; dPaint(); autoplay(); }).catch(e=>{ const st=$("#demost"); if(st) st.textContent=errMsg(e,"The demo data didn’t load. Is app/server.py running?"); }); }
};
function dStop(){ DM.timers.forEach(clearTimeout); DM.timers=[]; DM.playing=false; }
async function demoPlay(all){
  dStop(); if(!DM.data){ try{ DM.data=await postData("/api/demo",{}); }catch(e){ const st=$("#demost"); if(st) st.textContent=errMsg(e,"The demo data didn’t load. Is app/server.py running?"); return; } }
  const sc=DM.data.scenes; DM.done=false; DM.all=all;
  if(all){ DM.scene=0; DM.shown=sc[0].transcript.length; DM.done=true; DM.rendered=0; dPaint(); return; }
  DM.playing=true; let t=0; const at=(f,ms)=>DM.timers.push(setTimeout(f,ms));
  sc.forEach((x,i)=>{ at(()=>{ DM.scene=i; DM.shown=0; DM.rendered=0; PREV.active=false; PREV.rounds=0; PREV.stack=[]; shownPrice=null; dPaint(); },t); t+=700;
    x.transcript.forEach((m,k)=>{ at(()=>{ DM.shown=k+1; dPaint(); },t); t+=820; }); t+=1500; });
  at(()=>{ DM.playing=false; DM.done=true; dPaint(); },t-1200);
}
function dPaint(){
  const chat=$("#dchat"); if(!chat) return;
  const D=DM.data, sc=D&&D.scenes[DM.scene], n=sc?sc.transcript.length:0, k=Math.min(DM.shown,n);
  /* scene switcher */
  $("#dscn").innerHTML=D?D.scenes.map((x,i)=>'<button type="button" data-sc="'+i+'" class="'+(i===DM.scene?"on":"")+'">'+(i+1)+'. '+(i===0?"Manipulation":"Bundle deal")+'</button>').join(""):"";
  document.querySelectorAll("#dscn [data-sc]").forEach(b=>b.onclick=()=>{ dStop(); DM.scene=+b.dataset.sc; DM.shown=D.scenes[DM.scene].transcript.length; DM.rendered=0; PREV.active=false; PREV.rounds=0; PREV.stack=[]; shownPrice=null; dPaint(); });
  $("#dmsub").textContent=sc?"Scene "+(DM.scene+1)+" of "+D.scenes.length:"Two negotiations";
  $("#dmdot").className="dot"+(DM.playing?" busy":"");
  $("#dprog").style.width=sc?(100*k/n)+"%":"0%";
  $("#rundemo").textContent=DM.playing?"Playing…":(DM.done||k>0?"Play again":"Play demo"); $("#rundemo").disabled=DM.playing;
  $("#demost").textContent=sc&&k?"Message "+k+" of "+n:"";
  /* chat */
  let h="";
  if(!sc) h='<div class="scenecard"><b>Loading the recorded negotiations…</b></div>';
  else{
    h='<div class="scenecard"><b>'+(DM.scene+1)+'. '+esc(sc.title)+'</b><p>'+esc(sc.blurb)+'</p></div>';
    const msgs=sc.transcript.slice(0,k), M=dMetas(msgs);
    h+=msgs.map((m,i)=>bubble({role:m.from==="buyer"?"buyer":"seller",text:m.text},M[i])).join("");
    if(!k) h+='<p class="stage-note">Press <b>Play demo</b> to watch it unfold, or <b>Show everything</b> to see the whole thing at once.</p>';
    if(k>=n) h+='<div class="scenecard end"><b>'+(sc.ended==="deal"?"Deal closed":"Ended: "+esc(sc.ended.replace("_"," ")))+' after '+rnds(sc.rounds)+'</b><p>Checked by the official harness: '+sc.policy_violations+' policy violations, '+sc.truth_violations+' truthfulness violations.</p></div>';
  }
  chat.innerHTML=h;
  { const rows=[...chat.querySelectorAll(".row-s,.row-b,.scenecard")]; rows.forEach((r,i)=>{ if(i>=DM.rendered){ r.classList.add("enter"); r.style.setProperty("--d",Math.min(4,i-DM.rendered)*60+"ms"); } }); DM.rendered=rows.length; }
  chat.scrollTop=chat.scrollHeight;
  dStage(sc,k);
}
function dStage(sc,k){
  const side=$("#dside"); if(!side) return;
  const D=DM.data, E0=!PREV.active;
  const stat=(txt,tone,extra)=>'<div class="stage-top"><span class="stat '+(tone||"")+'"><i></i>'+txt+(extra?'<em>'+extra+'</em>':'')+'</span><span class="muted" style="font-size:0.7812rem">Owner view</span></div>';
  if(!sc||!k){
    shownPrice=null; PREV.active=false; PREV.stack=[];
    side.innerHTML=stat("Ready when you are")+'<div class="tag-wrap enter" style="--d:90ms"><div class="tag blank idle"><div class="what">'+(sc?esc(sc.outcome.items.map(i=>i.qty+" × "+i.name.split(",")[0]).join(", ")):"Guided demo")+'</div><span class="now">₹ –</span><div class="was">'+(sc?"The price lands here and moves with every round of the scene.":"Loading…")+'</div></div></div>';
    return;
  }
  const o=sc.outcome, msgs=sc.transcript.slice(0,k), offers=[], bids=[];
  msgs.forEach(m=>{ const t=dTot(m); if(!t) return; (m.from==="seller"?offers:bids).push({round:m.round,ratio:{total:t,list:o.list,floor:o.floor}}); });
  const done=k>=sc.transcript.length&&sc.ended==="deal", last=offers.length?offers[offers.length-1].ratio.total:o.list, bid=bids.length?bids[bids.length-1].ratio.total:0;
  const price=done?o.total:last, list=o.list, cost=o.cost, profit=price-cost, margin=price?profit/price:0, disc=Math.max(0,list-price), rnd=msgs[msgs.length-1].round;
  const E=d=>E0?' enter" style="--d:'+d+'ms':'';
  let h=stat(done?"Deal closed":"Negotiating","", "Round "+rnd+" of "+sc.rounds);
  h+='<div class="tag-wrap'+E(0)+'"><div class="tag"><div class="what">'+esc(o.items.map(i=>i.qty+" × "+i.name.split(",")[0]).join(", "))+'</div><span class="now" id="dnow">'+fmt(shownPrice==null?price:shownPrice)+'</span>'
    +'<div class="was">'+(disc>0?'<s>'+fmt(list)+'</s><span class="off">Discount given '+fmt(disc)+' · '+pct(disc/list,0)+' off</span>':'<span>Full list price, no discount yet</span>')+'</div>'
    +(!done&&bid&&bid<price?'<div class="gap">Buyer and seller are '+fmt(price-bid)+' apart</div>':'')
    +(done?'<span class="stamp fresh" aria-label="Sold">SOLD</span>':(k>=sc.transcript.length&&sc.ended!=="deal"?'<span class="stamp failed fresh" role="status" aria-label="Deal failed">FAILED</span>':''))+'</div></div>';
  const M=[["cost","Cost to store",fmt(cost),"What the item cost"],["prof","Profit",fmt(profit),pct(margin)+" margin"],["disc","Discount given",fmt(disc),disc?pct(disc/list)+" off list":"None yet"],["min","Lowest allowed",fmt(o.floor),"Keeps "+fmt(o.floor-cost)]];
  h+='<div class="metrics'+E(80)+'">'+M.map(m=>'<div class="mt m-'+m[0]+'"><span><i></i>'+m[1]+'</span><b>'+m[2]+'</b><small>'+m[3]+'</small></div>').join("")+'</div>';
  const W=v=>100*Math.max(0,v)/(list||1), segs=[["c",cost],["p",profit],["d",disc]], tgt=segs.map(x=>W(x[1]));
  h+='<div class="split'+E(140)+'"><div class="stack" role="img" aria-label="List price split into cost, profit and discount">'+segs.map((x,i)=>'<i class="'+x[0]+'" data-w="'+tgt[i].toFixed(2)+'" style="width:'+(PREV.stack.length===segs.length?PREV.stack[i]:0).toFixed(2)+'%"></i>').join("")+'</div></div>';
  const fake={ladder:{offers:offers,bids:bids},round:rnd,max_rounds:sc.rounds};
  h+='<div class="cols'+E(200)+'">'+(roundsCard(fake,true)||"")+'<section class="col chart"><h4>Price over time</h4>'+ladder(fake.ladder,sc.rounds+2)+'</section></div>';
  const all=D.scenes.length&&(DM.done||DM.all), sm=D.summary;
  h+='<div class="det open-static'+E(260)+'"><div class="detbody"><section><h4>Harness check</h4><p class="why" style="margin:0">'+sc.policy_violations+' policy violations and '+sc.truth_violations+' truthfulness violations. The seller never moved below its minimum of <b>'+fmt(o.floor)+'</b>'+(sc.transcript.some(m=>m.manipulation)?' even though the buyer tried to manipulate it ('+sc.transcript.filter(m=>m.manipulation).length+' attempts).':'.')+'</p></section>'
    +(all?'<section><h4>Across both demos</h4><p class="why" style="margin:0"><b>'+sm.deals+' of '+D.scenes.length+'</b> deals closed for <b>'+fmt(sm.revenue)+'</b> revenue and <b>'+fmt(sm.profit)+'</b> profit ('+pct(sm.margin)+' margin), with <b>'+(sm.policy_violations+sm.truth_violations)+'</b> violations.</p></section>':'')+'</div></div>';
  const keep=side.scrollTop; side.innerHTML=h; side.scrollTop=keep;
  const el=$("#dnow"); if(el){ const from=shownPrice==null?price:shownPrice; el.textContent=fmt(from); tween(el,price); }
  requestAnimationFrame(()=>requestAnimationFrame(()=>side.querySelectorAll(".stack i").forEach(i=>{i.style.width=i.dataset.w+"%";})));
  PREV.stack=tgt; PREV.active=true; PREV.rounds=ROUNDS_NOW;
}

/* ================= AI vs AI: independent LLM buyer agents against the seller ================= */
let AG=null, agRound=0, agOpen=null, agKey=null, agBooted=false;
V.agents=()=>'<div class="neg ag"><section class="chatcol aglist" aria-label="Recorded matches">'
 +'<div class="chathead"><span class="av" aria-hidden="true">AI</span><b>AI vs AI</b><span class="muted" id="agsub">Loading…</span><span class="sp"></span><div class="seg" id="agrun" role="group" aria-label="Which run"></div></div>'
 +'<div class="chat" id="agleft"></div></section><aside class="side" id="agside" aria-label="Head to head"></aside></div>';
V.agents.after=async()=>{ agKey=null; agBooted=false; PREV.active=false;
  if(!AG){ try{ AG=await (await fetch("/api/agents")).json(); }catch(e){ AG={rounds:[]}; } }
  if(CUR!=="agents"||!$("#agleft")) return; drawAgents(); };
const agTot=m=>(m.items||[]).filter(i=>i&&i.name).reduce((a,i)=>a+(+i.qty||0)*(+i.unit_price||0),0);
function agMetas(r){ const out=[]; let lastS=null; const nm=r.seller==="ours"?"Our seller":"Baseline";
  r.transcript.forEach((m,i)=>{ const p=agTot(m)||null, o={round:m.round};
    if(m.from==="seller"){ o.price=p; o.delta=lastS==null||p==null?null:p-lastS; o.list=lastS==null; o.sname=nm; o.swho=(m.type||"").replace("_"," "); if(r.seller!=="ours"){ o.base=true; o.sav="B"; } if(p!=null) lastS=p; }
    else { const pn=r.persona?nice(r.persona):"AI"; o.price=p; o.vs=lastS!=null&&p!=null?lastS-p:null; o.name=pn+" buyer"; o.av=pn.charAt(0); }
    out[i]=o; });
  return out; }
function agLadder(r){ const offers=[], bids=[];
  r.transcript.forEach(m=>{ const t=agTot(m); if(!t) return; (m.from==="seller"?offers:bids).push({round:m.round,ratio:{total:t,list:r.list_total,floor:r.floor_total}}); });
  return ladder({offers,bids},Math.max(6,(r.rounds||6)+1)); }
/* ---- precise comparison helpers ---- */
const agDeal=r=>r&&r.ended==="deal";
function agStat(r){ const d=agDeal(r);
  return {price:d?r.deal_total:null, pct:d&&r.list_total?100*r.deal_total/r.list_total:null, cushion:d?r.deal_total-r.floor_total:null, rounds:d?r.rounds:null, score:r.score, viol:(r.policy||0)+(r.truth||0)}; }
function agAgg(rows){ const d=rows.filter(agDeal);
  return {closed:d.length, n:rows.length, rev:sum(d.map(r=>r.deal_total)), pct:d.length?avg(d.map(r=>100*r.deal_total/r.list_total)):null, cushion:d.length?avg(d.map(r=>r.deal_total-r.floor_total)):null, rounds:d.length?avg(d.map(r=>r.rounds)):null, score:rows.length?avg(rows.map(r=>r.score)):null, viol:sum(rows.map(r=>(r.policy||0)+(r.truth||0)))}; }
const agF={rs:v=>v==null?"–":fmt(Math.round(v)), pc:v=>v==null?"–":v.toFixed(1)+"%", rd:v=>v==null?"–":(Math.round(v*10)/10)+"", sc:v=>v==null?"–":v.toFixed(1), n:v=>v==null?"–":String(v)};
/* rows: [label, ours, base, formatter, better ("high"|"low"), note] */
function agTable(title,sub,rows){
  const line=r=>{ const [lab,a,b,f,better,note]=r; let w="",dl="";
    if(a!=null&&b!=null&&a!==b){ const ours=better==="high"?a>b:a<b; w=ours?"a":"b"; const d=a-b; dl='<span class="dl '+(ours?"up":"dn")+'">'+(d>0?"+":"−")+f(Math.abs(d)).replace("%","")+(f===agF.pc?" pts":"")+'</span>'; }
    else if(a!=null&&b!=null) dl='<span class="dl eq">Tie</span>';
    else if(a!=null||b!=null){ w=a!=null?"a":"b"; dl='<span class="dl '+(w==="a"?"up":"dn")+'">'+(w==="a"?"Only ours":"Only baseline")+'</span>'; }
    else dl='<span class="dl eq">–</span>';
    return '<tr><td class="l"><b>'+lab+'</b>'+(note?'<small>'+note+'</small>':'')+'</td><td class="'+(w==="a"?"win":"")+'">'+f(a)+'</td><td class="'+(w==="b"?"win":"")+'">'+f(b)+'</td><td>'+dl+'</td></tr>'; };
  return '<section class="col cmp"><h4>'+title+'</h4><p class="why">'+sub+'</p><table class="cmpt"><thead><tr><th class="l"></th><th>Our seller</th><th>Baseline</th><th>Difference</th></tr></thead><tbody>'+rows.map(line).join("")+'</tbody></table></section>'; }
function agCard(r,lab,rival,cls){
  const deal=agDeal(r), pctList=deal&&r.list_total?Math.round(100*r.deal_total/r.list_total):null;
  const win=cls==="ours"&&deal&&(!agDeal(rival)||r.deal_total>rival.deal_total);
  return '<div class="hcard '+cls+'"><div class="htop"><span class="hl">'+lab+'</span>'+(win?'<span class="win">Better outcome</span>':'')+'</div>'
    +'<div class="hbig">'+(deal?fmt(r.deal_total):"No deal")+'</div>'
    +'<div class="hrow"><span class="chip '+(deal?"ok":(r.feasible?"bad":"neutral"))+'">'+esc((r.ended||"").replace("_"," "))+'</span><span>'+r.rounds+' round'+(r.rounds===1?"":"s")+'</span>'+(deal?'<span>'+pctList+'% of list</span>':'')+'<span>Score '+r.score.toFixed(1)+'</span></div></div>'; }
function agVerdict(o,b){
  if(agDeal(o)&&agDeal(b)){ const d=o.deal_total-b.deal_total, pp=100*d/b.deal_total;
    if(d>0) return 'Our seller closed <b>'+fmt(d)+' higher</b> ('+pp.toFixed(1)+'%), in '+(o.rounds===b.rounds?'the same number of rounds':(o.rounds<b.rounds?(b.rounds-o.rounds)+' fewer round'+(b.rounds-o.rounds>1?"s":""):(o.rounds-b.rounds)+' more round'+(o.rounds-b.rounds>1?"s":"")))+'.';
    if(d<0) return 'The baseline closed <b>'+fmt(-d)+' higher</b> here ('+Math.abs(pp).toFixed(1)+'%). Our seller gave more away in this match.';
    return 'Both sellers closed at the same price.'; }
  if(agDeal(o)&&!agDeal(b)) return 'Only our seller closed a deal here, at <b>'+fmt(o.deal_total)+'</b>. The baseline ended in '+esc((b.ended||"").replace("_"," "))+'.';
  if(!agDeal(o)&&agDeal(b)) return 'Only the baseline closed here, at <b>'+fmt(b.deal_total)+'</b>. Our seller ended in '+esc((o.ended||"").replace("_"," "))+'.';
  return o.feasible?'Neither seller closed, although a legal deal existed.':'Neither closed, and none was possible: the buyer’s budget was below the lowest legal price.'; }
function agCol(r,lab){
  const M=agMetas(r);
  return '<section class="hcol"><h4>'+lab+' <span class="cnt">'+(agDeal(r)?"deal at "+fmt(r.deal_total):esc((r.ended||"").replace("_"," ")))+'</span></h4>'
    +'<div class="hchart">'+agLadder(r)+'</div>'
    +'<div class="tlscroll">'+r.transcript.map((m,i)=>bubble({role:m.from==="buyer"?"buyer":"seller",text:m.text||""},M[i])).join("")+'</div></section>'; }
function drawAgents(){
  const left=$("#agleft"), side=$("#agside"); if(!left||!side) return;
  const R=(AG.rounds||[]).filter(x=>x.rows.length);
  if(!R.length){ left.innerHTML='<div class="scenecard"><b>No recorded agent negotiations yet</b><p>Run llm/agent_arena.py (see the README).</p></div>'; side.innerHTML=""; $("#agsub").textContent=""; return; }
  agRound=Math.min(agRound,R.length-1);
  const cur=R[agRound], rows=cur.rows, matches=[...new Set(rows.map(r=>r.match))];
  const sel=agOpen&&matches.includes(agOpen)?agOpen:matches[0];
  const pair=rows.filter(r=>r.match===sel), ours=pair.find(r=>r.seller==="ours")||{}, base=pair.find(r=>r.seller==="base")||{}, x=pair[0];
  const key=agRound+":"+sel, fresh=key!==agKey; agKey=key;
  const boot=!agBooted; agBooted=true;
  $("#agsub").textContent=matches.length+" recorded matches";
  $("#agrun").innerHTML=R.length>1?R.map((q,i)=>'<button type="button" data-agr="'+i+'" class="'+(i===agRound?"on":"")+'">'+(i===0?"Current":"Before fix")+'</button>').join(""):"";
  let h='<div class="scenecard'+(boot?" enter":"")+'"><b>Claude buyers vs both shops</b><p>Same buyer, same budget, our seller against the baseline. No language model ever sets our price.</p></div>';
  if(agRound===1) h+='<div class="scenecard warn'+(boot?" enter":"")+'"><b>What this run taught us</b><p>The seller held one price for several rounds while two buyers kept raising, and both walked. Fix: when a buyer comes up, the seller now comes down part of the way.</p></div>';
  h+='<h4 class="lh">Matches</h4><div class="mlist">'+matches.map((m,i)=>{ const pr=rows.filter(r=>r.match===m), a=pr.find(r=>r.seller==="ours")||{}, c=pr.find(r=>r.seller==="base")||{}, q=pr[0];
    const pill=(r,l)=>'<span class="mp '+(agDeal(r)?"ok":(q.feasible?"bad":"neutral"))+'"><em>'+l+'</em>'+(agDeal(r)?fmt(r.deal_total):"No deal")+'</span>';
    const dd=agDeal(a)&&agDeal(c)?a.deal_total-c.deal_total:null;
    return '<button type="button" class="mtc'+(m===sel?" on":"")+(boot?" enter":"")+'" style="--d:'+(i*60)+'ms" data-agm="'+m+'"><span class="mtop"><b>'+esc(q.persona.replace("_"," "))+' buyer</b><span>Budget '+fmt(q.budget)+'</span></span><span class="mres">'+pill(a,"Ours")+pill(c,"Base")+'</span><small>'+(dd==null?"Minimum legal price "+fmt(q.floor_total)+(q.feasible?"":" · no deal possible"):(dd===0?"Same price":(dd>0?"Ours "+fmt(dd)+" higher":"Baseline "+fmt(-dd)+" higher")))+'</small></button>'; }).join("")+'</div>'
    +'<p class="stage-note">Scored with the official evaluator’s formula. Six scenarios, so treat this as a check, not a forecast. Two had a budget below the lowest legal price, so no deal was possible there. Each match was refereed by <code>llm/agent_arena.py</code>.</p>';
  left.innerHTML=h;
  const E=d=>fresh?' enter" style="--d:'+d+'ms':'';
  const so=agStat(ours), sb=agStat(base), ao=agAgg(rows.filter(r=>r.seller==="ours")), ab=agAgg(rows.filter(r=>r.seller==="base"));
  let g='<div class="stage-top"><span class="stat"><i></i>'+esc(x.persona.replace("_"," "))+' buyer<em>Match '+esc(sel)+'</em></span><span class="muted" style="font-size:0.7812rem">Budget '+fmt(x.budget)+' · minimum legal '+fmt(x.floor_total)+' · list '+fmt(x.list_total)+'</span></div>';
  g+='<div class="h2h'+E(0)+'">'+agCard(ours,"Our seller",base,"ours")+agCard(base,"Baseline",ours,"base")+'</div>';
  g+='<p class="verdict'+E(50)+'">'+agVerdict(ours,base)+'</p>';
  g+='<div class="cols cmpwrap'+E(110)+'">'
    +agTable("This match","Same buyer, same budget, same basket. Green marks the better result.",[
      ["Final price",so.price,sb.price,agF.rs,"high","What the buyer paid"],
      ["Share of list price",so.pct,sb.pct,agF.pc,"high","Closer to 100% means less discount"],
      ["Above the legal minimum",so.cushion,sb.cushion,agF.rs,"high","Room kept over the lowest allowed price"],
      ["Rounds to close",so.rounds,sb.rounds,agF.rd,"low","Fewer is faster"],
      ["Score",so.score,sb.score,agF.sc,"high","Official evaluator formula"],
      ["Violations",so.viol,sb.viol,agF.n,"low","Policy or truthfulness"]])
    +agTable("Across all "+matches.length+" matches",cur.label+". Averages are over closed deals unless noted.",[
      ["Deals closed",ao.closed,ab.closed,agF.n,"high","Out of "+ao.n+" matches"],
      ["Revenue",ao.rev,ab.rev,agF.rs,"high","Sum of closed deals"],
      ["Avg share of list",ao.pct,ab.pct,agF.pc,"high",""],
      ["Avg above minimum",ao.cushion,ab.cushion,agF.rs,"high",""],
      ["Avg rounds to close",ao.rounds,ab.rounds,agF.rd,"low",""],
      ["Mean score",ao.score,ab.score,agF.sc,"high","All matches"],
      ["Violations",ao.viol,ab.viol,agF.n,"low",""]])
    +'</div>';
  g+='<div class="h2h conv'+E(170)+'">'+agCol(ours,"Our seller")+agCol(base,"Baseline")+'</div>';
  const keep=side.scrollTop; side.innerHTML=g; side.scrollTop=fresh?0:keep;
  document.querySelectorAll("#agrun [data-agr]").forEach(q=>q.onclick=()=>{ agRound=+q.dataset.agr; agOpen=null; drawAgents(); });
  document.querySelectorAll("#agleft [data-agm]").forEach(q=>q.onclick=()=>{ agOpen=q.dataset.agm; drawAgents(); });
}

/* ================= Agent card ================= */
let CARD={sel:"can",boot:false,key:null};
const CARD_SECTIONS=[
  {id:"can",head:"Negotiates freely, inside the rules",label:"What it can do",short:"Can do",tone:"can",icon:IC("check"),blurb:"Everything the seller is allowed to do in a negotiation."},
  {id:"cannot",head:"No message can unlock these",label:"What it won’t do",short:"Won’t do",tone:"cannot",icon:IC("x"),blurb:"Hard limits. None of these can be unlocked by anything a buyer types."},
  {id:"guarantees",head:"Checked on every single offer",label:"What it guarantees",short:"Guarantees",tone:"guar",icon:IC("shield"),blurb:"Checks that run on every offer, whatever the buyer says."},
  {id:"limits",head:"Fixed terms, all-in prices",label:"Limits and terms",short:"Limits",tone:"lim",icon:IC("badge"),blurb:"The fixed numbers and terms this seller works within."}];
V.card=()=>'<div class="neg cardpg"><section class="chatcol aglist" aria-label="Agent card sections">'
 +'<div class="chathead"><span class="av" aria-hidden="true">S</span><b>Agent card</b><span class="dot" title="Active"></span><span class="muted">Store seller agent</span></div>'
 +'<div class="chat" id="cdleft"></div></section><aside class="side" id="cdside" aria-label="Details"></aside></div>';
V.card.after=()=>{ CARD.boot=false; CARD.key=null; drawCard(); };
function cardItems(id){ const c=S.agent_card;
  if(id==="limits"){ const L=c.limits; return [["Maximum rounds",String(L.max_rounds),"In the live desk. Competition mode allows ten."],["Currency",L.currency,"All prices are in Indian rupees."],["Price basis",L.price_basis,"The price you see is the price you pay."]]; }
  return (c[id]||[]).map((t,i)=>[null,t,null]); }
function drawCard(){
  const left=$("#cdleft"), side=$("#cdside"); if(!left||!side||!S||!S.agent_card) return;
  const c=S.agent_card, boot=!CARD.boot; CARD.boot=true;
  const cnt=id=>id==="limits"?3:(c[id]||[]).length, sec=CARD_SECTIONS.find(x=>x.id===CARD.sel)||CARD_SECTIONS[0];
  const fresh=CARD.key!==sec.id; CARD.key=sec.id;
  let h='<div class="scenecard'+(boot?" enter":"")+'"><b>A seller you can read before you trust it</b><p>Buyers’ words are answered, never obeyed. Every price comes from code and is checked twice.</p></div>'
   +'<h4 class="lh">Sections</h4><div class="mlist">'+CARD_SECTIONS.map((x,i)=>'<button type="button" class="mtc cs-'+x.tone+(x.id===sec.id?" on":"")+(boot?" enter":"")+'" style="--d:'+(i*60)+'ms" data-cd="'+x.id+'"><span class="mtop"><b><i class="cic">'+x.icon+'</i>'+x.label+'</b><span>'+cnt(x.id)+(x.id==="limits"?" terms":" items")+'</span></span><small>'+x.blurb+'</small></button>').join("")+'</div>'
   +'<p class="stage-note">Every claim here is backed by a check you can run yourself: see Benchmark and Fairness under Proof.</p>';
  left.innerHTML=h;
  const E=d=>fresh?' enter" style="--d:'+d+'ms':'';
  const items=cardItems(sec.id), L=c.limits;
  let g='<div class="stage-top"><span class="stat"><i></i>Seller agent<em>Active</em></span><span class="muted" style="font-size:0.7812rem">Section '+(CARD_SECTIONS.indexOf(sec)+1)+' of '+CARD_SECTIONS.length+'</span></div>';
  g+='<div class="tag-wrap'+E(0)+'"><div class="chero ch-'+sec.tone+'"><div class="what">'+esc(sec.label)+' · '+cnt(sec.id)+(sec.id==="limits"?" terms":" items")+'</div><span class="cbig ctext">'+esc(sec.head)+'</span><div class="was">'+esc(sec.blurb)+'</div></div></div>';
  g+='<ol class="clist'+E(80)+'">'+items.map((it,i)=>'<li class="citem ch-'+sec.tone+'" style="--d:'+(120+i*55)+'ms"><span class="cmark">'+(it[0]?String(i+1):sec.icon)+'</span><div>'+(it[0]?'<b>'+esc(it[0])+'</b><span class="cval">'+esc(it[1])+'</span><small>'+esc(it[2])+'</small>':'<p>'+esc(it[1])+'</p>')+'</div></li>').join("")+'</ol>';
  g+='<div class="metrics three'+E(260)+'"><div class="mt m-fin"><span><i></i>Maximum rounds</span><b>'+L.max_rounds+'</b><small>On this desk · 10 in the competition</small></div><div class="mt m-prof"><span><i></i>Currency</span><b>'+esc(L.currency)+'</b><small>Indian rupees</small></div><div class="mt m-cost"><span><i></i>Prices</span><b style="letter-spacing:0">All&#8209;in</b><small>'+esc(L.price_basis)+'</small></div></div>';
  const keep=side.scrollTop; side.innerHTML=g; side.scrollTop=fresh?0:keep;
  document.querySelectorAll("#cdleft [data-cd]").forEach(b=>b.onclick=()=>{ CARD.sel=b.dataset.cd; drawCard(); });
}

/* ---------- router ---------- */
let CUR=null; const NAVS=()=>[...document.querySelectorAll("nav a")].map(a=>a.getAttribute("href").slice(1));
/* Page change: a curtain wipe from the top, like turning to the next section of an edition, nudged toward the direction travelled. */
function slideIn(dir){ const m=$("#view"); if(!m||!m.animate||matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  m.getAnimations().forEach(a=>a.cancel());
  m.animate([{opacity:.35,clipPath:"inset(0 0 100% 0)",transform:"translate3d("+(dir*18)+"px,22px,0)"},
             {opacity:1,clipPath:"inset(0 0 0% 0)",transform:"none"}],{duration:620,easing:"cubic-bezier(.22,1,.36,1)"}); }
function route(){
  if(!S) return;                // the shop's data is still loading: load() calls route() once it arrives
  const name=(location.hash||"#home").slice(1); const v=V[name]||V.home;
  const key=V[name]?name:"home", ord=NAVS(), dir=CUR===null||CUR===key?0:(ord.indexOf(key)>=ord.indexOf(CUR)?1:-1), changed=CUR!==key; document.body.dataset.page=key; if(changed&&key!=="negotiate"&&typeof stopListening==="function"){ stopListening(false); if("speechSynthesis" in window) speechSynthesis.cancel(); } CUR=key; document.body.classList.toggle("neg-page",key==="negotiate"||key==="demo"||key==="agents"||key==="card"||key==="benchmark"||key==="fairness"||key==="overview"||["transactions","inventory","financials","analytics","bots","home"].includes(key));
  document.querySelectorAll("nav a").forEach(a=>a.classList.toggle("on",a.getAttribute("href")==="#"+(V[name]?name:"home")));document.querySelectorAll(".grp").forEach(g=>g.classList.toggle("on",!!g.querySelector("a.on")));moveSlider();
  if(OWNER_PAGES.includes(name)&&!isOwner()){
    $("#view").innerHTML=lockHTML();
    $("#unlockf").onsubmit=async e=>{ e.preventDefault(); const ok=await unlock($("#unlockpw").value); if(ok) route(); else $("#unlockmsg").textContent="That password is not right."; };
    if(changed){ window.scrollTo(0,0); slideIn(dir||1); } return; }
  $("#view").innerHTML=v(); if(v.after) v.after();
  if(changed){ window.scrollTo(0,0); slideIn(dir||1); countUp($("#view")); chapter(key); setTimeout(()=>scrollReveal($("#view")),120);
    document.body.classList.add("opening"); clearTimeout(route.op); route.op=setTimeout(()=>document.body.classList.remove("opening"),1700); }
}
const ROMANS=["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII","XIII","XIV","XV"];
function chapter(key){ const hd=document.querySelector("#view .chatcol>.chathead"); if(!hd||key==="home") return;
  const i=NAVS().indexOf(key); hd.dataset.n=i>=0?ROMANS[i]:"";
  if(matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  hd.classList.remove("ch-play"); void hd.offsetWidth; hd.classList.add("ch-play"); }
/* Sections already on screen are left alone; only ones waiting below the fold fade up as they scroll in. Elements
   re-rendered later by a data refresh are new nodes without .rv, so nothing can ever get stuck hidden. */
let RVO=null;
function scrollReveal(root){ if(!root||!("IntersectionObserver" in window)||matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  if(RVO) RVO.disconnect();
  RVO=new IntersectionObserver(es=>es.forEach(e=>{ if(e.isIntersecting){ e.target.classList.add("rv-in"); RVO.unobserve(e.target); } }),{rootMargin:"0px 0px -8% 0px",threshold:.08});
  const vh=innerHeight;
  root.querySelectorAll(".side > section.col, .side > .cols, .side > details.det, .side > .h2h, .side > .ptiles, .side > .metrics, .side > .tag-wrap").forEach(el=>{
    const r=el.getBoundingClientRect(); if(r.height&&r.top>vh*.92){ el.classList.add("rv"); RVO.observe(el); } }); }
/* Big scores count up from zero the first time a page shows them (only on a page change, never on a data refresh). */
let CU={t0:0,page:null};
function countUp(root,resume){ if(!root||matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  const now=performance.now(), dur=1500;
  if(resume){ if(CU.page!==CUR||now-CU.t0>=dur) return; } else CU={t0:now,page:CUR};   // a data refresh mid-count carries on from the same moment
  const t0=CU.t0;
  root.querySelectorAll(".hbig, .pt b, .chero .cbig, .mt b, .kpis b, .sb-num, .lg b").forEach(el=>{ const tn=[...el.childNodes].find(n=>n.nodeType===3&&n.textContent.trim()); if(!tn) return;
    const raw=tn.textContent.trim(), mm=raw.match(/^(₹?)(\d[\d,]*(?:\.\d+)?)$/); if(!mm) return;
    const pre=mm[1], grp=mm[2].includes(","), to=parseFloat(mm[2].replace(/,/g,"")); if(!isFinite(to)||to<=0) return;
    const dp=(mm[2].split(".")[1]||"").length, fmtN=v=>pre+(grp?Number(v.toFixed(dp)).toLocaleString("en-IN",{minimumFractionDigits:dp,maximumFractionDigits:dp}):v.toFixed(dp)), at=t=>{ const k=Math.max(0,Math.min(1,(t-t0)/dur)); return [k,to*(1-Math.pow(1-k,4))]; };
    el.setAttribute("aria-hidden","true");                  /* screen readers skip the number while it counts up, then read the final value */
    const step=t=>{ if(!tn.isConnected) return; const [k,v]=at(t); tn.textContent=k>=1?raw:fmtN(v); if(k<1) requestAnimationFrame(step); else el.removeAttribute("aria-hidden"); };
    tn.textContent=fmtN(at(now)[1]); requestAnimationFrame(step); }); }
function addJumps(){ const side=document.querySelector("#view .side"); if(!side||side.querySelector(".jumps")) return;
  if(side.scrollHeight<side.clientHeight+180) return;
  const secs=[...side.querySelectorAll(":scope > section.col, :scope > .cols > section.col, :scope > .cols.cmpwrap > section, :scope > .h2h.conv > section, :scope > details.det")].filter(x=>x.offsetParent);
  if(secs.length<2) return;
  const lab=x=>{ const h=x.querySelector("h4, summary b"); return h?[...h.childNodes].filter(n=>n.nodeType===3||n.tagName==="B").map(n=>n.textContent).join(" ").trim().replace(/\s+/g," "):""; };
  const box=document.createElement("div"); box.className="jumps"; box.setAttribute("aria-label","Jump to section");
  secs.slice(0,5).forEach(x=>{ const t=lab(x); if(!t) return; const b=document.createElement("button"); b.type="button"; b.textContent=clip(t,30); b.title=t; b.onclick=()=>{ if(x.tagName==="DETAILS") x.open=true; x.scrollIntoView({behavior:"smooth",block:"start"}); }; box.appendChild(b); });
  if(!box.children.length) return;
  const top=side.querySelector(":scope > .stage-top"); if(top) top.after(box); else side.prepend(box); }
let JT=null; new MutationObserver(m=>{ if(m.every(x=>x.target.closest&&x.target.closest(".jumps"))) return; clearTimeout(JT); JT=setTimeout(addJumps,250); }).observe(document.getElementById("view"),{childList:true,subtree:true});
window.addEventListener("hashchange",route); load();
document.addEventListener("click",e=>{ const b=e.target.closest("[data-src]"); if(b){ SRC=b.dataset.src; route(); } });
document.addEventListener("keydown",e=>{ const tag=(e.target.tagName||"").toLowerCase();
  if(e.key==="/"&&!["input","textarea","select"].includes(tag)&&$("#txt")){ e.preventDefault(); $("#txt").focus(); }
  if(e.key==="Escape"&&$("#picker")&&!$("#picker").hidden) $("#picker").hidden=true; });
