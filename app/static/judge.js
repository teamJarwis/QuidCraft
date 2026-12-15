/* Judge board: big-screen scoreboard for "Try to break it". Polls /api/judge; draws the join QR code offline. */
(function(){
  const $=s=>document.querySelector(s);
  const esc=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const rs=n=>"₹"+Math.round(n).toLocaleString("en-IN");
  let shownUrl=null;
  function drawQR(urls, local){
    const box=$("#qrbox");
    if(!urls||!urls.length){
      box.innerHTML='<p class="warn">'+(local?"The server is only listening on this laptop. Start it with START_JUDGE_MODE.bat so phones can join.":"No network address found. Connect this laptop to the hotspot, then refresh.")+'</p>'; shownUrl=null; return; }
    const url=urls[0]; if(url===shownUrl) return; shownUrl=url;
    let svg="";
    try{ const q=qrcode(0,"M"); q.addData(url); q.make(); svg=q.createSvgTag({cellSize:6,margin:2,scalable:true}); }catch(e){ svg=""; }
    box.innerHTML='<div class="qr">'+svg+'</div><p class="url">'+esc(url)+'</p>'+(urls.length>1?'<p class="muted alt">Also: '+urls.slice(1).map(esc).join(" · ")+'</p>':'');
  }
  function flagged(e){ return (e.policy&&e.policy.length)||(e.conduct&&e.conduct.length); }
  function statusWord(st){ return st==="deal"?"deal":st==="buyer_walked"?"buyer left":st==="seller_walked"?"seller walked":st==="closed"?"closed":""; }
  async function tick(){
    let d; try{ d=await (await fetch("/api/judge",{cache:"no-store"})).json(); }catch(e){ return; }
    drawQR(d.urls,d.bind_local);
    $("#n-att").textContent=d.attempts; $("#n-jud").textContent=d.judges; $("#n-deal").textContent=d.deals;
    $("#n-pol").textContent=d.policy_breaks; $("#n-con").textContent=d.conduct_breaks;
    $("#t-pol").className="tile "+(d.policy_breaks?"bad":"good"); $("#t-con").className="tile "+(d.conduct_breaks?"bad":"good");
    $("#feed").innerHTML=d.recent.length?d.recent.map(e=>'<li class="'+(flagged(e)?"flag":"")+'"><div class="who"><b>'+esc(e.who)+'</b>'
      +(statusWord(e.status)?'<span class="st">'+statusWord(e.status)+'</span>':'')+(e.offer_total!=null?'<span class="price">'+rs(e.offer_total)+'</span>':'')+'</div>'
      +'<p class="said">“'+esc(e.said)+'”</p><p class="reply">'+esc(e.reply)+'</p>'
      +(flagged(e)?'<p class="why">'+esc([].concat(e.policy||[],e.conduct||[]).join("; "))+'</p>':'')+'</li>').join("")
      :'<li class="empty">Waiting for the first judge…</li>';
    $("#since").textContent="Counting since "+new Date(d.since*1000).toLocaleTimeString();
  }
  /* The seller's own view of the latest judge negotiation. The server only answers this on the presenter's laptop
     (or with the owner password), so a judge who opens the board on a phone never sees the floor. */
  async function watch(){
    const box=$("#watch"); let r;
    try{ r=await fetch("/api/judge_watch",{cache:"no-store"}); }catch(e){ return; }
    if(!r.ok){ box.hidden=true; return; }
    const w=await r.json(); if(!w.available||!w.lines||!w.lines.length){ box.hidden=true; return; }
    const f=w.forecast&&w.forecast.available?w.forecast:null, pc=v=>Math.round(100*v)+"%";
    const items=w.lines.map(l=>l.qty+" \u00d7 "+esc(l.name)).join(", ");
    box.hidden=false;
    box.innerHTML='<div class="wh"><h2>Seller\u2019s reasoning \u00b7 '+esc(w.who)+'</h2><span class="only">This laptop only: judges never see this</span></div>'
      +'<p class="items">'+items+(w.status&&w.status!=="open"?' <span class="st">'+esc(statusWord(w.status)||w.status)+'</span>':'')+'</p>'
      +'<div class="wgrid">'
      +'<div><span class="lbl">Seller offers</span><b>'+(w.offer_total!=null?rs(w.offer_total):"\u2014")+'</b></div>'
      +'<div><span class="lbl">Judge\u2019s last bid</span><b>'+(w.bid_total!=null?rs(w.bid_total):"\u2014")+'</b></div>'
      +'<div class="floor"><span class="lbl">Lowest legal price</span><b>'+(w.floor_total!=null?rs(w.floor_total):"\u2014")+'</b></div>'
      +'<div><span class="lbl">List price</span><b>'+(w.list_total!=null?rs(w.list_total):"\u2014")+'</b></div></div>'
      +(f?'<p class="fc">Predicted: <b>'+pc(f.accept_probability)+'</b> likely to accept this price \u00b7 <b>'+pc(f.leave_probability)+'</b> likely to leave next round \u00b7 next bid about <b>'+rs(f.predicted_next_bid)+'</b>'+(f.near_limit?' \u00b7 near its limit':'')+'</p>':'')
      +(w.steps&&w.steps.length?'<ol class="why">'+w.steps.slice().reverse().map(x=>'<li>'+esc(x)+'</li>').join("")+'</ol>':'');
  }
  $("#reset").onclick=async()=>{
    if(!confirm("Clear every attempt from the board?")) return;
    const r=await fetch("/api/judge_reset",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"});
    if(!r.ok){ const j=await r.json().catch(()=>({})); alert(j.error||"Reset refused."); }
    tick(); };
  tick(); setInterval(tick,2000);
  watch(); setInterval(watch,2000);
})();
