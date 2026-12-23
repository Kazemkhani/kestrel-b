/* The shop: how many of each, one total, her voice and the product it names, and the phone's own language on a first
   visit. Every address, word and price comes from the page (window.DATA); this file calls no one. */
(function(){
  "use strict";
  var D=window.DATA,$=function(s,r){return(r||document).querySelector(s)},all=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  var KEY="silah_items_"+D.sticker,form=$(".list"),bar=$(".bar"),items={},asked=new URLSearchParams(location.search),early=window.EARLY?window.EARLY.got:[];   // one basket for each shop
  if(window.EARLY)window.EARLY.off();
  function get(k,s){try{return(s||sessionStorage).getItem(k)}catch(e){return null}}
  function put(k,v,s){try{(s||sessionStorage).setItem(k,v)}catch(e){}}

  function str(){return D.products.filter(function(p){return items[p.id]}).map(function(p){return p.id+":"+items[p.id]}).join(",")}
  // at most twelve different things in one order, as the server reads them (server/order.py): as many as a shop can hold
  function room(id){return items[id]||D.products.filter(function(p){return items[p.id]}).length<12}
  function add(id,q){if(D.one&&!items[id])items={};                     // Silah reads her one product at a time (server/orders.py): choosing another moves the choice
    if(room(id))items[id]=Math.min(20,(items[id]||0)+q)}
  // The basket: from the address (a change of language carries it there), else as this phone left it; then every plus pressed before this file arrived.
  (asked.get("i")||get(KEY)||"").split(",").forEach(function(x){var a=x.split(":"),q=Math.min(20,parseInt(a[1],10)||0);
    if(q>0&&!items[a[0]]&&D.products.some(function(p){return p.id===a[0]}))add(a[0],q)});
  early.forEach(function(id){add(id,1)});

  // First visit: the phone's language, once. A choice made here, or a link that names a language, is remembered on this phone.
  if(asked.has("lang"))put("silah_lang",D.lang,localStorage);
  else{
    var known=function(x){return $('.lang a[data-lang="'+x+'"]')},mine=get("silah_lang",localStorage);
    var want=/^[a-z]{2}$/.test(mine||"")&&known(mine)?mine:(navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||"en"])
      .map(function(x){return String(x).toLowerCase().split("-")[0]}).filter(function(x){return/^[a-z]{2,3}$/.test(x)&&known(x)})[0]||"en";
    if(want!==D.lang){put(KEY,str());if(asked.has("i"))asked.set("i",str());asked.set("lang",want);location.replace(location.pathname+"?"+asked.toString());return}}

  document.addEventListener("click",function(e){var d=$(".lang[open]");if(d&&!d.contains(e.target))d.removeAttribute("open")});
  document.addEventListener("keydown",function(e){var d=$(".lang[open]");if(e.key==="Escape"&&d){d.removeAttribute("open");$("summary",d).focus()}});

  function money(v){return String(Math.round(v*100)/100)}
  function paint(bump){
    var n=0,sum=0,ask=0;
    D.products.forEach(function(p){var q=items[p.id]||0,li=$('.p[data-id="'+p.id+'"]');n+=q;if(q){if(p.v==null)ask+=q;else sum+=q*p.v}
      li.classList.toggle("in",q>0);$("output",li).textContent=q;$("output",li).hidden=!q;$(".minus",li).hidden=!q;
      $(".plus",li).setAttribute("aria-disabled",q>=20||!D.one&&!room(p.id)?"true":"false")});
    bar.hidden=!n;bar.classList.toggle("sum",sum>0);document.body.classList.toggle("has-bar",n>0);
    $("[data-n]").textContent=n;$("[data-sum]").textContent=sum?money(sum)+" "+D.cur:"";$("[data-more]").textContent=sum&&ask?"+ "+D.ask:"";
    if(bump){var b=$(".bar-n");b.classList.remove("bump");void b.offsetWidth;b.classList.add("bump")}
    put(KEY,str());all(".lang a[data-lang]").forEach(function(a){a.search="?"+(n?"i="+str()+"&":"")+"lang="+a.dataset.lang});
    // The address beats the saved basket on every load, so an old list left in it would come back after an order or a reload.
    if(asked.has("i")||asked.has("new"))history.replaceState(null,"",location.pathname+"?"+(n?"i="+str()+"&":"")+"lang="+D.lang);
    document.body.style.setProperty("--bar",(n?bar.offsetHeight:0)+"px")}
  all(".p").forEach(function(li){var id=li.dataset.id,plus=$(".plus",li);
    plus.type="button";                                              // without this script it is a submit button that orders one
    plus.addEventListener("click",function(){if(plus.getAttribute("aria-disabled")==="true")return;add(id,1);paint(true)});
    $(".minus",li).addEventListener("click",function(){items[id]=Math.max(0,(items[id]||0)-1);if(!items[id])plus.focus();paint(true)})});
  form.addEventListener("submit",function(e){e.preventDefault();if(!str())return;
    var seen=D.products.filter(function(p){return items[p.id]}).map(function(p){return p.k}).join(",");   // what this page showed of each: the server compares it (server/order.py mark)
    location.href=form.getAttribute("action")+"?i="+str()+"&k="+seen+"&lang="+D.lang});
  paint();

  // Her voice, in place: what she is saying now, in the buyer's language, and the product it names.
  var v=$("[data-voice]");
  if(v){var said=$("[data-said]"),label=$("[data-label]"),words=all("[data-w]"),audio=$("[data-test=voice-audio]",v),btn=$("[data-play]",v);
    var show=function(i){var s=D.segs[i],on=!!s;
      if(!on&&!audio.paused){return}                                 // a breath between phrases: keep the last words
      v.classList.toggle("speaking",on);said.hidden=!on;label.hidden=on;if(on)said.textContent=s[2].replace(/[،,.。।۔，]$/,"");
      words.forEach(function(w,j){w.classList.toggle("on",j===i)});
      all(".p").forEach(function(li){li.classList.toggle("said",on&&li.dataset.id===s[3])})};
    if(v.dataset.len)window.Silah.voice(v,D.segs,show);
    else{                                                            // a note nobody measured: the phone says how long it is, and no words move
      var first=function(){if(audio.paused)audio.play().catch(function(){});else audio.pause()};
      v.classList.add("no-length");btn.addEventListener("click",first);
      audio.addEventListener("play",function(){btn.setAttribute("aria-pressed","true")});
      audio.addEventListener("pause",function(){btn.setAttribute("aria-pressed","false")});
      audio.addEventListener("loadedmetadata",function(){
        if(v.dataset.len||!isFinite(audio.duration)||!audio.duration)return;
        v.dataset.len=audio.duration;$("input[type=range]",v).max=audio.duration;v.classList.remove("no-length");
        btn.removeEventListener("click",first);window.Silah.voice(v,null,null);
        if(!audio.paused)audio.dispatchEvent(new Event("play"))});
      audio.preload="metadata"}}

  // "Hear this shop in your language": a file made beforehand, never a live voice.
  var l=$("[data-test=listen-button]");
  if(l){var a=null;l.addEventListener("click",function(){if(!a){a=new Audio(l.dataset.src);a.setAttribute("data-test","listen-audio");document.body.appendChild(a);
      a.onplay=function(){l.setAttribute("aria-pressed","true")};a.onpause=a.onended=function(){l.setAttribute("aria-pressed","false")}}
      if(a.paused){all("audio").forEach(function(x){if(x!==a)x.pause()});a.play().catch(function(){})}else a.pause()})}
})();
