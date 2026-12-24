/* The order pages. The server writes every word, line and state; this file only sends the buyer to WhatsApp and says what
   happens next, checks the form beside each field, and turns the page from night to day when she has said yes. */
(function(){
  "use strict";
  var $=function(s,r){return(r||document).querySelector(s)},all=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  function get(k){try{return sessionStorage.getItem(k)}catch(e){return null}}
  function put(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
  var SENT="silah_form_sent";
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
  if(f){
    // The form's own order code stays in its address, so Back and Send again is the same order. If the reply to a Send was lost and the
    // form is opened again for the same thing, it takes the code it was sent with: still one order. The order page forgets that code.
    var x=f.elements,at=new URL(f.dataset.at,location.href),what=x.sticker.value+" "+x.p.value+":"+x.quantity.value,sentAs=null;
    try{sentAs=JSON.parse(get(SENT))}catch(e){}
    if(sentAs&&sentAs.what===what&&Date.now()-sentAs.at<600000&&x.order_sig.value){x.order_code.value=sentAs.code;x.order_sig.value=sentAs.sig;at.searchParams.set("c",sentAs.code);at.searchParams.set("s",sentAs.sig);
      all(".lang a").forEach(function(a){var u=new URL(a.href);u.searchParams.set("c",sentAs.code);u.searchParams.set("s",sentAs.sig);a.href=u.href})}
    if(x.order_sig.value)history.replaceState(null,"",at.pathname+at.search.replace(/%3A/g,":").replace(/%2C/g,","));
    f.addEventListener("submit",function(e){var first=null;
      all("[required]",f).forEach(function(i){
        var ok=i.type==="checkbox"?i.checked:i.type==="tel"?/^\+?\p{Nd}{8,15}$/u.test(i.value.replace(/[\s\-().]/g,"")):!!i.value.trim(),err=$("#"+i.id+"-err");
        i.setAttribute("aria-invalid",ok?"false":"true");if(err)err.hidden=ok;if(!ok&&!first)first=i});
      if(first){e.preventDefault();first.focus()}
      else if(x.order_sig.value)put(SENT,JSON.stringify({what:what,code:x.order_code.value,sig:x.order_sig.value,at:Date.now()}))});
    var bad=$("[aria-invalid=true]",f);if(bad)bad.focus()}

  /* her answer: the hall's own thread, and the day colour that opens from her face the first time the page shows her yes */
  var o=$("[data-ost]");
  if(o){var th=new window.Silah.Thread($(".ost-th")),row=$(".ost-her"),last=0,key="silah_seen_"+o.dataset.code,was=get(key),yes=o.classList.contains("is-yes");
    var span=function(){var p=$(".face",row),s=$(".ost-sil",row),r=document.documentElement.dir==="rtl",wide=row.clientWidth;
      th.set({x:r?wide-(p.offsetWidth+6):p.offsetWidth+6,y:row.clientHeight/2},{x:s.offsetLeft+s.offsetWidth*.5,y:s.offsetTop+s.offsetWidth*.14},10,26);th.frame(0);
      var a=o.getBoundingClientRect(),h=p.getBoundingClientRect();o.style.setProperty("--hx",h.left+h.width/2-a.left+"px");o.style.setProperty("--hy",h.top+h.height/2-a.top+"px")};
    span();addEventListener("resize",span);
    try{sessionStorage.removeItem(SENT)}catch(e){}
    // Ask whether her answer has come, every 3 seconds for four minutes (a call takes one or two) and then every 30, and open the page again only then: nothing moves under a reader for no reason
    if("live" in o.dataset){var look=function(){if(document.hidden)return;
        fetch(location.href,{cache:"no-store"}).then(function(r){return r.ok?r.text():""}).then(function(t){var m=/ data-v="([0-9a-f]+)"/.exec(t);if(m&&m[1]!==o.dataset.v)location.reload()}).catch(function(){})};
      var asked=0;setInterval(function(){if(++asked<=80||asked%10===0)look()},3000);document.addEventListener("visibilitychange",look)}
    if(yes&&was!=="yes"&&!window.Silah.still){o.classList.add("before");void o.offsetWidth;requestAnimationFrame(function(){requestAnimationFrame(function(){o.classList.add("opening");o.classList.remove("before")})})}
    put(key,yes?"yes":"no");
    requestAnimationFrame(function tick(ts){if(ts-last>=(window.Silah.still?500:40)){var dt=Math.min(.1,(ts-last)/1000);last=ts;
      th.level(o.dataset.stage==="waiting"?(ts/1000%2.6<1.1?.9:.05):.05,-1);if(!document.hidden)th.frame(dt)}requestAnimationFrame(tick)})}
})();
