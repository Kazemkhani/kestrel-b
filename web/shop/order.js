/* The order pages. The server writes every word, line and state; this file only sends the buyer to WhatsApp and says what
   happens next, checks the form beside each field, and turns the page from night to day when she has said yes. */
(function(){
  "use strict";
  var $=function(s,r){return(r||document).querySelector(s)},all=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  function get(k){try{return sessionStorage.getItem(k)}catch(e){return null}}
  function put(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
  document.addEventListener("click",function(e){var d=$(".lang[open]");if(d&&!d.contains(e.target))d.removeAttribute("open")});
  document.addEventListener("keydown",function(e){var d=$(".lang[open]");if(e.key==="Escape"&&d){d.removeAttribute("open");$("summary",d).focus()}});

  /* her own WhatsApp: once it has opened, the page turns to night, because Silah knows nothing more */
  var w=$("[data-owa]");
  if(w){var code=w.dataset.code,sent="silah_sent_"+code;
    // the code stays in this page's own address with the server's signature for it, so a reload or the back button shows the same order and is not a second tap
    if(code&&w.dataset.sig){var u=new URL(location.href);if(u.searchParams.get("c")!==code){u.searchParams.set("c",code);u.searchParams.set("s",w.dataset.sig);history.replaceState(null,"",u.pathname+u.search.replace(/%3A/g,":").replace(/%2C/g,","))}}
    var gone=function(){all(".o-head,.o-msg").forEach(function(x){x.hidden=true});var g=$("[data-gone]");g.hidden=false;scrollTo(0,0);g.focus({preventScroll:true})};
    all("[data-wa]").forEach(function(a){a.addEventListener("click",function(){if(code)put(sent,"1");setTimeout(gone,900)})});
    if(code&&get(sent))gone()}

  /* the form: each mistake is said under its own field, in the page's language, and nothing leaves the phone until it is right */
  var f=$("[data-form]");
  if(f){f.addEventListener("submit",function(e){var first=null;
      all("[required]",f).forEach(function(i){
        var ok=i.type==="checkbox"?i.checked:i.type==="tel"?/^\+?\p{Nd}{8,15}$/u.test(i.value.replace(/[\s\-().]/g,"")):!!i.value.trim(),err=$("#"+i.id+"-err");
        i.setAttribute("aria-invalid",ok?"false":"true");if(err)err.hidden=ok;if(!ok&&!first)first=i});
      if(first){e.preventDefault();first.focus()}});
    var bad=$("[aria-invalid=true]",f);if(bad)bad.focus()}

  /* her answer: the hall's own thread, and the day colour that opens from her face the first time the page shows her yes */
  var o=$("[data-ost]");
  if(o){var th=new window.Silah.Thread($(".ost-th")),row=$(".ost-her"),last=0,key="silah_seen_"+o.dataset.code,was=get(key),yes=o.classList.contains("is-yes");
    var span=function(){var p=$(".face",row),s=$(".ost-sil",row),r=document.documentElement.dir==="rtl",wide=row.clientWidth;
      th.set({x:r?wide-(p.offsetWidth+6):p.offsetWidth+6,y:row.clientHeight/2},{x:s.offsetLeft+s.offsetWidth*.5,y:s.offsetTop+s.offsetWidth*.14},10,26);th.frame(0);
      var a=o.getBoundingClientRect(),h=p.getBoundingClientRect();o.style.setProperty("--hx",h.left+h.width/2-a.left+"px");o.style.setProperty("--hy",h.top+h.height/2-a.top+"px")};
    span();addEventListener("resize",span);
    if(yes&&was!=="yes"&&!window.Silah.still){o.classList.add("before");void o.offsetWidth;requestAnimationFrame(function(){requestAnimationFrame(function(){o.classList.add("opening");o.classList.remove("before")})})}
    put(key,yes?"yes":"no");
    requestAnimationFrame(function tick(ts){if(ts-last>=(window.Silah.still?500:40)){var dt=Math.min(.1,(ts-last)/1000);last=ts;
      th.level(o.dataset.stage==="waiting"?(ts/1000%2.6<1.1?.9:.05):.05,-1);if(!document.hidden)th.frame(dt)}requestAnimationFrame(tick)})}
})();
