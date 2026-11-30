/* Top-bar navigation: active-tab slider and dropdown menus. */
function moveSlider(){const n=document.querySelector("nav"),sl=n&&n.querySelector(".slider");if(!sl)return;
 const a=n.querySelector(":scope>a.on")||n.querySelector(".grp.on>.tab");
 if(!a){sl.style.opacity=0;return}
 const x=(a.parentElement===n?a.offsetLeft:a.parentElement.offsetLeft)+"px",first=!sl.dataset.ready; if(first)sl.style.transition="none";
 sl.style.opacity=1;sl.style.width=a.offsetWidth+"px";sl.style.transform="translateX("+x+")";
 if(first){sl.getBoundingClientRect();sl.style.transition="";sl.dataset.ready=1;}}
(function(){const n=document.querySelector("nav");
 const closeAll=f=>n.querySelectorAll(".grp.open").forEach(g=>{g.classList.remove("open");g.querySelector(".tab").setAttribute("aria-expanded","false");if(f&&f!==g)return});
 n.querySelectorAll(".grp>.tab").forEach(b=>b.addEventListener("click",e=>{e.stopPropagation();const g=b.parentElement,was=g.classList.contains("open");closeAll();if(!was){g.classList.add("open");b.setAttribute("aria-expanded","true");}}));
 n.addEventListener("click",e=>{if(e.target.closest(".menu a"))closeAll()});
 document.addEventListener("click",e=>{if(!e.target.closest(".grp"))closeAll()});
 document.addEventListener("keydown",e=>{if(e.key==="Escape"){const o=n.querySelector(".grp.open .tab");closeAll();o&&o.focus()}});
 n.querySelectorAll(".menu a").forEach(a=>{const i=NAVS().indexOf(a.getAttribute("href").slice(1));if(i>=0&&!a.querySelector(".rn")){const e=document.createElement("em");e.className="rn";e.setAttribute("aria-hidden","true");e.textContent=ROMANS[i];a.appendChild(e);}});addEventListener("resize",moveSlider);setTimeout(moveSlider,300);if(window.ResizeObserver)new ResizeObserver(moveSlider).observe(n);if(document.fonts&&document.fonts.ready)document.fonts.ready.then(moveSlider);})();
