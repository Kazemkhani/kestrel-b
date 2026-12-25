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

  /* her answer: the hall's own thread, and the day colour that opens from her face the first time the page shows her yes.
     Nothing here waits for thread.js: if it did not arrive, only the thread and the opening are missing. */
  var o=$("[data-ost]"),S=window.Silah,th=null,last=0,span=function(){};
  function show(){var row=$(".ost-her"),key="silah_seen_"+o.dataset.code,was=get(key),yes=o.classList.contains("is-yes"),shop=$('a[href^="/s/"]',o);
    // this order is stored: the shop's list starts empty again, so the next order never holds this one too
    if(was===null&&shop)try{sessionStorage.removeItem("silah_items_"+shop.pathname.split("/")[2])}catch(e){}
    if(S){th=new S.Thread($(".ost-th"));span=function(){var p=$(".face",row),s=$(".ost-sil",row),r=document.documentElement.dir==="rtl",wide=row.clientWidth;
      th.set({x:r?wide-(p.offsetWidth+6):p.offsetWidth+6,y:row.clientHeight/2},{x:s.offsetLeft+s.offsetWidth*.5,y:s.offsetTop+s.offsetWidth*.14},10,26);th.frame(0);
      var a=o.getBoundingClientRect(),h=p.getBoundingClientRect();o.style.setProperty("--hx",h.left+h.width/2-a.left+"px");o.style.setProperty("--hy",h.top+h.height/2-a.top+"px")};
      span();var opens=o;
      if(yes&&was!=="yes"&&!S.still){opens.classList.add("before");void opens.offsetWidth;requestAnimationFrame(function(){requestAnimationFrame(function(){opens.classList.add("opening");opens.classList.remove("before")})})}}
    put(key,yes?"yes":"no")}
  if(o){show();addEventListener("resize",function(){span()});
    try{sessionStorage.removeItem(SENT)}catch(e){}
    // Ask whether her answer has come, every 3 seconds for ten minutes (a call takes one or two) and then every 30. The answer is drawn from
    // the page that was just fetched, never by loading it a second time: in a hall with poor signal that second request could fail, and the
    // browser's own "no internet" page would stand where her yes belongs. With no reply in 8 seconds it asks again beside the first; an older reply
    // never replaces a newer one.
    var asked=0,busy=0,sent=0,shown=0,look=function(){if(document.hidden||Date.now()<busy||!("live" in o.dataset))return;busy=Date.now()+8000;var me=++sent;
      fetch(location.href,{cache:"no-store"}).then(function(r){return r.ok?r.text():""}).then(function(t){
        var n=new DOMParser().parseFromString(t,"text/html").querySelector("[data-ost]");if(!n)return;var far=function(x){return{waiting:1,picked_up:3,handed_over:4}[x.dataset.stage]||2},step=far(n)-far(o);if(step<0||step===0&&me<shown)return;shown=Math.max(me,shown);if(n.dataset.v===o.dataset.v)return;
        var moved=n.dataset.stage!==o.dataset.stage;o.parentNode.replaceChild(n,o);o=n;show();
        if(moved){scrollTo(0,0);o.tabIndex=-1;o.style.outline="0";o.focus({preventScroll:true})}})      // a screen reader reads her answer, as after a reload
        .catch(function(){}).then(function(){if(me===sent)busy=0})};
    setInterval(function(){if(++asked<=200||asked%10===0)look()},3000);document.addEventListener("visibilitychange",look);
    if(S)requestAnimationFrame(function tick(ts){if(ts-last>=(S.still?500:40)){var dt=Math.min(.1,(ts-last)/1000);last=ts;
      th.level(o.dataset.stage==="waiting"?(ts/1000%2.6<1.1?.9:.05):.05,-1);if(!document.hidden)th.frame(dt)}requestAnimationFrame(tick)})}
})();
