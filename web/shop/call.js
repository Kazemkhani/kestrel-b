/* The call screen. One reducer, four real server events, one picture.
   What the server truly knows during a call (server/agent_tools.py, server/calls.py):
     call_placed      calls.place() noted that it rang her
     call_answered    the presenter's key, or the provider's call status: never guessed
     heard            create_draft_shop was asked for: her words (phone numbers already masked) and the agent's pointers into them
     draft            create_draft_shop answered: every price read from her words by code, seven languages
     published        publish_shop answered: she said yes to the read-back she heard
     ask_again / call_failed / call_ended    a 422, a refused call, a call that stopped before her yes
   Her words arrive once, when she has finished, never while she is speaking: until then only the thread moves. */
(function(){
  "use strict";
  var S=window.Silah,still=S.still;
  var DATES='<svg viewBox="-13.3 -4.3 10.2 8.7" aria-hidden="true"><g transform="translate(-10.6 .8) rotate(24)"><ellipse rx="1.85" ry="2.85" fill="#CA824B"/><path d="M-1.85 .2A1.85 2.85 0 0 0 1.85 .2A1.85 1.4 0 0 1-1.85 .2Z" fill="#9C5E2E" opacity=".28"/><ellipse cx="-.6" cy="-1.2" rx=".5" ry=".95" fill="#E2AD7C"/></g><g transform="translate(-5.6 .8) rotate(-24)"><ellipse rx="1.85" ry="2.85" fill="#CA824B"/><path d="M-1.85 .2A1.85 2.85 0 0 0 1.85 .2A1.85 1.4 0 0 1-1.85 .2Z" fill="#9C5E2E" opacity=".28"/><ellipse cx="-.6" cy="-1.2" rx=".5" ry=".95" fill="#E2AD7C"/></g><path d="M-9.44-1.8Q-8.1-4-6.76-1.8" fill="none" stroke="#E2AD7C" stroke-width=".42" stroke-linecap="round" class="dt"/><circle cx="-8.1" cy="-2.9" r=".6" fill="#E2AD7C" class="dk"/></svg>';
  var LINES={
    idle:["When her phone rings, her shop begins.","يرنّ هاتفها، فيبدأ متجرها."],
    ring:["Silah is calling {n}.","صِلة تتصل بـ{a}."],
    talk:["Listen to her.","اسمعوها."],
    check:["Her own words.","كلماتها هي."],
    more:["and {k} more","و{k} غيرها"],
    back:["Is all of this right?","هل هذا كله صحيح؟"],
    yes:["She said yes.","نعم"],
    open:["Her shop is open.","متجرها مفتوح."],
    openNo:["Her shop is ready.","متجرها جاهز."],
    again:["Silah asks her once more.","صِلة تسألها مرة ثانية."],
    fail:["The call did not go through.","لم تتم المكالمة."],
    ended:["The call ended. Nothing is online.","انتهت المكالمة. لم يُنشر شيء."]};
  var SUBS={
    talk:["Her words land here once she has finished.","كلامها يصل هنا عندما تنتهي."],
    slowtalk:["Still talking. No app, no typing.","ما زالت تتكلم. بلا تطبيق ولا كتابة."],
    heard:["Every price comes from the words it heard.","كل سعر من الكلام الذي سمعته صِلة."],
    check:["Checking every price against the words it heard.","نطابق كل سعر مع الكلام المسموع."],
    back:["Nothing is online until she says yes.","لا يُنشر شيء قبل أن تقول نعم."],
    openNo:["The Silah team will tie her stickers to it.","فريق صِلة يربط ملصقاتها به."]};
  var NONE=["No price said. It stays empty.","لم تقل سعراً، فبقي فارغاً."];
  var CUR={en:"AED",ar:"درهم"};
  function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
  // A second lock: whatever the server sends, seven or more digits in a row never reach this screen.
  function noPhone(s){return String(s||"").replace(/[+(]?[0-9٠-٩۰-۹](?:[\s\-.\/()]*[0-9٠-٩۰-۹]){6,}/g,"•••")}

  /* Her words, cut into one phrase per product, from the quotes the tool really receives. */
  function phrases(words,products){
    var out=[],cur=0;words=noPhone(words);
    var at=products.map(function(p){var i=words.indexOf(p.name_quote,cur);if(i>=0)cur=i+p.name_quote.length;return i});
    products.forEach(function(p,i){
      var a=at[i];if(a<0){out.push({p:i,text:p.name_quote,price:p.price_quote});return}
      var next=words.length;for(var j=i+1;j<at.length;j++)if(at[j]>=0){next=at[j];break}
      while(a>0&&!/[.،,؟?]/.test(words[a-1]))a--;
      var q=p.price_quote?words.indexOf(p.price_quote,at[i]):-1,b;
      if(q>=0&&q<next)b=q+p.price_quote.length;else{b=words.indexOf(".",at[i]);if(b<0||b>next)b=next}
      out.push({p:i,text:words.slice(a,b).trim(),price:p.price_quote})});
    return out}

  function Call(root,o){
    o=o||{};this.o=o;this.root=root;this.keep=root.className;root.classList.add("cs");root.dir="ltr";
    this.name=o.name||"the seller";this.nameAr=o.nameAr||"البائعة";
    root.innerHTML='<div class="canvas"><div class="photo" aria-hidden="true">'+["rest","up","tilt","glow"].map(function(n){return'<img class="'+n+'" alt="" src="/shop/art/phone-'+n+(o.small?'-800.webp" width="800" height="450"':'-1600.webp" width="1600" height="900"')+' decoding="async">'}).join("")+'</div>'+
      '<div class="fieldn"></div><div class="day"></div><svg class="th" aria-hidden="true"></svg>'+
      '<div class="sil">'+DATES+'</div><div class="her face">'+(o.noFace?'':'<img alt="" src="/shop/art/umm-hamad-face-520.webp" width="520" height="520">')+'<span class="ini" lang="ar"></span></div>'+
      '<p class="clock" data-clock></p><div class="say" aria-live="polite"></div><ul class="tags"></ul>'+
      (o.start?'<button type="button" class="start btn sand" data-start>'+o.start+'</button>':'')+'<div class="sticker"></div><p class="scan"><span lang="en">Scan it.</span> <span lang="ar" dir="rtl">امسح الرمز.</span></p><p class="sub"></p><ul class="lgs" aria-label="Language"></ul>'+
      '<a class="btn go" href="'+(o.shop||"#")+'">See her shop</a>'+
      '<p class="net" role="status"><i></i><span lang="en">Reconnecting. The call goes on.</span><span lang="ar" dir="rtl">نعيد الاتصال. المكالمة مستمرة.</span></p>'+
      '<p class="note">'+(o.note?'<span>'+o.note[0]+'</span><bdi lang="ar">'+o.note[1]+'</bdi>':'')+'</p></div>';
    var q=function(s){return root.querySelector(s)};
    this.el={canvas:q(".canvas"),say:q(".say"),sub:q(".sub"),tags:q(".tags"),clock:q("[data-clock]"),her:q(".her"),sil:q(".sil"),sticker:q(".sticker"),lgs:q(".lgs"),svg:q("svg.th"),go:q(".go")};
    this.th=new S.Thread(this.el.svg);this.who(this.name,this.nameAr);this.reset();
    var self=this,last=0;this.fit();
    if("ResizeObserver" in window)new ResizeObserver(function(){self.fit()}).observe(root);
    function tick(ts){
      if(!last||ts-last>=(still?240:38)){var dt=Math.min(.1,(ts-last)/1000||0);last=ts;self.beat();if(self.on&&!document.hidden){if(ts<self.moveTo)self.measure();self.th.frame(still?0:dt)}}
      requestAnimationFrame(tick)}
    requestAnimationFrame(tick);
  }
  var C=Call.prototype;
  C.hush=function(){Array.prototype.forEach.call(this.root.querySelectorAll(".flyer"),function(x){x.remove()});(this.tm||[]).forEach(clearTimeout);this.tm=[]};
  C.who=function(n,ar){this.name=noPhone(n);this.nameAr=noPhone(ar);this.root.querySelector(".ini").textContent=this.nameAr.replace(/^(أم\s+|ال)/,"").charAt(0)};
  C.reset=function(){this.hush();this.st=false;clearInterval(this.cyc);
    this.products=[];this.ph=[];this.draft=null;this.on=false;this.t0=null;this.said=-1;this.playing=false;this.pub=null;this.slow=false;
    this.root.className=this.keep+" cs "+(this.wide?"wide":"tall")+(this.o.noFace?" no-face":"");this.el.tags.innerHTML="";this.el.lgs.innerHTML="";this.th.hang=[];this.th.level(0,1);this.frozen=null;
    this.phase("idle");this.el.clock.textContent=""};
  C.later=function(ms,f){if(this.fast){f.call(this);return}var s=this;this.tm.push(setTimeout(function(){f.call(s)},ms))};
  C.phase=function(p){
    this.ph_=p;var r=this.root,on=!/^(idle|ring|fail)$/.test(p);r.setAttribute("data-phase",p);
    r.classList.toggle("is-on",on);this.on=on;
    ["talk","heard","back","yes","open"].forEach(function(k){r.classList.toggle("is-"+k,p===k||(k==="talk"&&(p==="again"||p==="ended")))});
    r.classList.toggle("is-day",p==="yes"||p==="open");
    r.classList.toggle("is-solo",on&&(p==="talk"||p==="again"));this.th.calm=p==="talk"?.45:0;this.moveTo=performance.now()+(still?0:1000);
    if(p!=="heard")this.line(p);else this.el.say.innerHTML="";this.sub(p);this.measure()};
  C.fill=function(s){return s.replace("{n}",esc(this.name).replace(/ /g,"\u00a0")).replace("{a}",esc(this.nameAr).replace(/ /g,"\u00a0"))};
  C.line=function(p){var k=p;if(p==="open")k=this.pub&&!this.pub.shop_pages.length?"openNo":"open";
    var l=LINES[k]||LINES.talk;this.el.say.innerHTML='<div class="line"><p lang="en" dir="ltr">'+this.fill(l[0])+'</p><p lang="ar" dir="rtl">'+this.fill(l[1])+'</p></div>'};
  C.sub=function(p){if(p==="open"&&this.pub&&!this.pub.shop_pages.length)p="openNo";var l=SUBS[p],k=this.products.length-6;if(p==="back"&&k>0)l=[l[0]+" ("+LINES.more[0].replace("{k}",k)+")",l[1]+" ("+LINES.more[1].replace("{k}",k)+")"];this.el.sub.innerHTML=l?'<span lang="en" dir="ltr">'+l[0]+'</span><span lang="ar" dir="rtl">'+l[1]+'</span>':""};
  C.now=function(){return performance.now()/1000};
  C.beat=function(){
    var t=this.frozen!=null?this.frozen:this.t0==null?0:this.now()-this.t0;
    if(this.t0!=null||this.frozen!=null)this.el.clock.textContent=S.clock(t);
    if(this.ph_==="talk"&&t>(this.o.slowTalk||75)&&!this.st){this.st=true;this.sub("slowtalk")}
    if(this.o.level){var v=this.o.level(this);this.th.level(v[0],v[1])}};
  C.net=function(slow){this.slow=slow;this.root.classList.toggle("is-slow",!!slow)};

  /* ---- the events ---- */
  C.apply=function(e){
    var self=this;
    if(e.type==="call_placed"){this.reset();if(e.name)this.who(e.name,e.name_ar||e.name);this.root.classList.toggle("no-face",!!(e.no_face||this.o.noFace));this.t0=this.now();this.phase("ring")}
    else if(e.type==="call_answered"){if(!this.on){this.t0=this.now();this.phase("talk")}}
    else if(e.type==="heard"){this.hear(e)}
    else if(e.type==="draft"){
      // A price goes to the tag with the same name, never to the tag in the same place: the server leaves out a product
      // whose name is not in her words. If the two lists differ, the checked one is shown at once.
      var left=this.products.slice(),pairs=e.products.map(function(p){var i=left.findIndex(function(m){return m&&m.name_quote===noPhone(p.name_quote||p.names.ar)}),m=left[i];if(m)left[i]=null;return m});
      this.draft=e;if(pairs.indexOf(undefined)>=0||left.some(Boolean)){this.hush();this.playing=false;pairs=e.products.map(function(p){return{name_quote:noPhone(p.name_quote||p.names.ar),price_quote:p.price_quote&&noPhone(p.price_quote),shown:true}});this.products=pairs;this.build()}
      e.products.forEach(function(p,i){var m=pairs[i];m.names=p.names;m.value=p.price.value;m.unit=p.unit_label;
        if(p.price_quote===null&&m.price_quote){m.price_quote=null;m.unread=true;m.li&&(m.li.querySelector(".q").textContent="")}});   // words that held no price are not shown as one
      this.stamp();if(!this.playing)this.readback()}
    else if(e.type==="published"){this.pub=e;this.finish();this.yes()}
    else if(e.type==="ask_again"){this.hush();this.playing=false;this.products=[];this.ph=[];this.draft=null;this.el.tags.innerHTML="";this.th.hang=[];this.phase("again")}   // what it heard made no shop: nothing of it stays on the wall
    else if(e.type==="call_failed"){this.phase("fail");this.t0=null;this.el.clock.textContent=""}
    else if(e.type==="call_ended"){if(!this.pub){this.finish();this.frozen=this.t0==null?0:this.now()-this.t0;this.phase("ended");}}
  };
  C.hear=function(e){
    this.hush();this.draft=null;                                                             // a second hearing never borrows the first one's prices
    var fresh=e.products.map(function(p){return{name_quote:noPhone(p.name_quote),price_quote:p.price_quote&&noPhone(p.price_quote),names:p.names||{ar:noPhone(p.name_quote)},value:undefined}});
    var had=this.products.map(function(p){return p.name_quote+"|"+(p.price_quote||"")});
    this.said=-1;this.ph=phrases(e.words_ar,fresh).filter(function(x){var f=fresh[x.p];return had.indexOf(f.name_quote+"|"+(f.price_quote||""))<0});  // a second draft: only what changed is said again
    fresh.forEach(function(f,i){var k=had.indexOf(f.name_quote+"|"+(f.price_quote||""));if(k>=0)f.shown=true});
    this.products=fresh;this.build();this.phase("heard");this.playing=true;this.next()};
  C.build=function(){
    var self=this;this.el.tags.innerHTML=this.products.slice(0,6).map(function(p){
      return'<li class="tag'+(p.shown?" on said":"")+'"><span class="hole"></span><span class="nm" data-nm lang="ar" dir="rtl">'+esc(p.name_quote)+'</span><span class="en" data-en></span>'+
        '<span class="amt"><bdi data-amt></bdi><small data-cur></small></span><span class="none" data-none></span>'+
        '<span class="q" lang="ar" dir="rtl">'+(p.price_quote?"«<b>"+esc(p.price_quote)+"</b>»":"")+'</span></li>'}).join("");
    Array.prototype.forEach.call(this.el.tags.children,function(li,i){self.products[i].li=li});
    this.measure()};
  C.next=function(){
    this.said++;var x=this.ph[this.said],self=this;
    if(!x){this.playing=false;if(this.draft)this.readback();else{this.el.say.innerHTML="";this.root.classList.remove("is-heard");this.line("check");this.sub("check");this.measure()}return}
    var html="",q=x.price?x.text.indexOf(x.price):-1;
    function w(s){return s.split(/\s+/).filter(Boolean).map(function(v){return"<span>"+esc(v)+"</span>"}).join(" ")}
    if(q>=0)html=w(x.text.slice(0,q))+' <span class="pr">'+w(x.price)+'</span>'+w(x.text.slice(q+x.price.length));
    else html=w(x.text);
    this.el.say.innerHTML='<p class="phrase" lang="ar" dir="rtl">'+html.replace(/،<\/span>\s*/,"،</span><br>")+"</p>";
    var ws=this.el.say.querySelectorAll(".phrase>span:not(.pr),.pr>span"),pr=this.el.say.querySelector(".pr"),step=this.o.word||120;
    Array.prototype.forEach.call(ws,function(s,i){self.later(160+i*step,function(){s.classList.add("on")})});
    var d=160+ws.length*step;
    if(pr)this.later(d+80,function(){pr.classList.add("mark")});
    this.later(d+440,function(){self.drop(x.p)});                                        // her tag drops from the line
    this.later(d+(pr?980:700),function(){self.fly(pr,x.p)});                               // the words for the price fall onto it, and become the price
    if(!this.fast)this.later(d+(this.o.hold||2500),function(){self.next()});else this.next()};
  C.fly=function(pr,i){var self=this,p=this.products[i];if(!p||!p.li)return;
    var land=function(){p.li.classList.add("said");self.stamp()};
    var b=p.li.querySelector(".q b");if(!pr||!b||still||this.fast||!pr.animate){land();return}
    var R=this.root.getBoundingClientRect(),a=pr.getBoundingClientRect(),z=b.getBoundingClientRect(),c=document.createElement("span"),k=a.width/pr.offsetWidth||1,w=z.width/a.width;
    c.className="flyer";c.lang="ar";c.dir="rtl";c.textContent=pr.textContent.trim().replace(/[.،]$/,"");c.style.cssText="left:"+(a.left-R.left)+"px;top:"+(a.top-R.top)+"px;width:"+a.width+"px;font-size:"+parseFloat(getComputedStyle(pr).fontSize)*k+"px;line-height:"+a.height+"px";
    this.root.appendChild(c);pr.classList.add("gone");
    c.animate([{transform:"none",color:"#E2AD7C"},{color:"#E2AD7C",offset:.68},{color:"#193F38",offset:.82},{color:"#193F38",transform:"translate("+(z.left-a.left)+"px,"+(z.top+z.height/2-a.top-a.height*w/2)+"px) scale("+w+")"}],{duration:560,easing:"cubic-bezier(.5,0,.3,1)",fill:"forwards"}).onfinish=function(){c.remove();land()};
    this.tm.push(setTimeout(function(){if(c.parentNode){c.remove();land()}},900))};
  C.drop=function(i){var p=this.products[i];if(!p||!p.li)return;p.shown=true;p.li.classList.add("on");
    var h=this.th.hang[i];if(h){h.on=true;if(!this.fast&&!still){h.fall=this.wide?-190:0;h.side=this.wide?0:-60;h.v=0}}};
  C.stamp=function(){var self=this;this.products.forEach(function(p){if(!p.li||p.value===undefined)return;self.name_(p);
      p.li.classList.toggle("noprice",p.value==null&&p.li.classList.contains("said"));if(p.value!=null&&p.li.classList.contains("said"))self.later(160,function(){p.li.classList.add("priced")})})};
  /* Before her yes: Arabic large, English under it. After it: the shop in one language at a time. */
  C.name_=function(p,l){var q=function(s){return p.li.querySelector(s)},n=q("[data-nm]"),en=q("[data-en]"),no=q("[data-none]"),cu=q("[data-cur]"),k=l||"ar",rtl=k==="ar"||k==="ur";
      n.textContent=noPhone(p.names[k]||p.names.en||p.names.ar);n.lang=k;n.dir=rtl?"rtl":"ltr";en.textContent=l?"":noPhone(p.names.en);en.lang="en";
      q("[data-amt]").textContent=p.value==null?"":String(p.value);cu.textContent=(this.o.cur||CUR)[k]||"AED";cu.lang=k;q(".amt").dir=rtl?"rtl":"ltr";
      if(l){no.textContent=(this.o.ask||{})[l]||"Ask for the price";no.lang=l;no.dir=n.dir}else{var a=this.o.ask||{},w=p.unread?[a.en||"",a.ar||""]:NONE;no.innerHTML='<span lang="ar" dir="rtl">'+esc(w[1])+'</span><span lang="en" dir="ltr">'+esc(w[0])+"</span>"}
      this.fitName(n)};
  C.fitName=function(n){n.style.fontSize="";if(!this.wide)return;var s=parseFloat(getComputedStyle(n).fontSize),m=s*.6;                    // a long name shrinks; it never breaks inside a word
      while(s>m&&(n.scrollWidth>n.clientWidth+1||n.scrollHeight>n.clientHeight+3)){s-=1;n.style.fontSize=s+"px"}};
  C.finish=function(){this.hush();this.playing=false;var self=this;
    this.products.forEach(function(p,i){if(!p.li)return;p.shown=true;p.li.classList.add("on","said");if(self.th.hang[i])self.th.hang[i].on=true;if(p.value!==undefined){self.name_(p);p.li.classList.toggle("noprice",p.value==null);if(p.value!=null)p.li.classList.add("priced")}})};
  C.readback=function(){this.phase("back")};
  C.yes=function(){var self=this;this.phase("yes");if(this.pub.hold)return;this.later(this.o.yesFor||3200,function(){self.open()})};
  C.open=function(){                                                                     // only in the languages her page really has
    var self=this,have=this.pub.languages,L=(this.o.langs||[]).filter(function(l){return!have||have.indexOf(l[0])>=0});this.phase("open");
    if(this.pub.shop_pages.length&&this.o.sticker){this.el.sticker.innerHTML=this.o.sticker;this.root.classList.add("has-sticker")}else this.root.classList.add("no-sticker");
    if(this.o.shop==null){this.el.go.hidden=!this.pub.shop_pages.length;this.el.go.href=this.pub.shop_pages[0]||"#"}   // a live call: her own page
    this.el.lgs.innerHTML=L.map(function(l){return'<li><button type="button" lang="'+l[0]+'" data-l="'+l[0]+'" aria-pressed="false">'+esc(l[1])+"</button></li>"}).join("");
    function show(l){self.products.forEach(function(p){if(p.li)self.name_(p,l)});Array.prototype.forEach.call(self.el.lgs.querySelectorAll("button"),function(b){b.setAttribute("aria-pressed",b.dataset.l===l)})}
    this.el.lgs.onclick=function(e){var b=e.target.closest("button");if(b){clearInterval(self.cyc);show(b.dataset.l)}};
    this.measure();show("ar");
    var i=L.map(function(l){return l[0]}).indexOf("ar");
    if(!still&&!this.fast)this.cyc=setInterval(function(){i=(i+1)%L.length;show(L[i][0])},2000);
  };
  /* ---- geometry: the thread runs from Silah's dates to her; each tag hangs from it ---- */
  C.fit=function(){
    var w=this.root.clientWidth,h=this.root.clientHeight;if(!w)return;var wide=w>=820&&w/h>1.15;this.wide=wide;
    this.root.classList.toggle("wide",wide);this.root.classList.toggle("tall",!wide);
    if(wide){var u=Math.min(w/1920,h/1080);this.el.canvas.style.transform="translate("+((w-1920*u)/2)+"px,"+((h-1080*u)/2)+"px) scale("+u+")"}else this.el.canvas.style.transform="";
    this.H=h;this.W=w;if(this.ph_)this.measure()};
  C.measure=function(){
    var e=this.el,W=this.wide,her=e.her,sil=e.sil,self=this;if(!her)return;
    var hx=her.offsetLeft+her.offsetWidth/2,hy=her.offsetTop+her.offsetHeight/2,sx=sil.offsetLeft+sil.offsetWidth/2,sy=sil.offsetTop+sil.offsetHeight*.17;
    var solo=this.root.classList.contains("is-solo"),stick=this.root.classList.contains("has-sticker");
    if(W){this.th.set(stick?{x:e.sticker.offsetLeft+e.sticker.offsetWidth-14,y:e.sticker.offsetTop+e.sticker.offsetHeight*.36}:{x:sx,y:sy+6},{x:stick?1960:her.offsetLeft-10,y:stick?e.sticker.offsetTop+e.sticker.offsetHeight*.36-8:hy},solo?10:stick?14:44,solo?250:120)}
    else this.th.set({x:sx,y:sy},{x:hx,y:her.offsetTop+her.offsetHeight+6},0,solo?120:24);
    var d=this.root.querySelector(".day");d.style.setProperty("--hx",(W?hx+1000:hx)+"px");d.style.setProperty("--hy",(W?hy+600:hy)+"px");
    var tags=Array.prototype.slice.call(e.tags.children),n=tags.length,old=this.th.hang;e.tags.classList.toggle("many",!W&&n>4);   // five or more on a phone: the English name waits, her words for the price do not
    if(W&&n){var right=stick?1856:1570,left=stick?922:310,tw=stick?222:292,gap=n>1?Math.min(40,(right-left-n*tw)/(n-1)):0,sc=Math.min(1,(right-left)/(n*tw+(n-1)*12));if(sc<1)gap=12;
      var total=(n*tw+(n-1)*gap)*sc,x0=right-Math.max(0,(right-left-total)/2);
      tags.forEach(function(t,i){t.style.left=(x0-(i+1)*tw*sc-i*gap*sc)+"px";t.style.top="";t.dataset.sc=sc;t.style.transformOrigin="0 0"})}
    else if(n){var top=(this.H<=699?124:this.H<=760?170:204),room=this.H-top-(this.ph_==="open"?236:this.products.length>6?196:this.H<=699?168:158),hh=Math.min(108,room/n);
      tags.forEach(function(t,i){t.style.left="";t.style.top=(top+i*hh)+"px";t.style.minHeight=Math.min(96,hh-8)+"px"})}
    this.th.hang=tags.map(function(t,i){
      var k=+t.dataset.sc||1,x=W?t.offsetLeft+t.offsetWidth*k/2:t.offsetLeft+t.offsetWidth-17,y=W?t.offsetTop+30*k:t.offsetTop+t.offsetHeight/2;if(!W)k=1;
      var h={x:x,y:y,u:self.th.u(x,y),on:self.products[i]&&self.products[i].shown,free:W?1:.6};
      if(old[i]){h.fall=old[i].fall;h.side=old[i].side;h.v=old[i].v}
      h.move=function(dx,dy){ // the string goes tight, the tag swings a little and settles
        if(h.fall||h.v){h.v=((h.v||0)-(h.fall||0)*.3)*.7;h.fall=(h.fall||0)+h.v;if(Math.abs(h.fall)<1.5&&Math.abs(h.v)<1.5)h.fall=h.v=0}
        if(h.side){h.side=Math.abs(h.side)<2?0:h.side*.62}
        h.drop=h.fall||0;t.style.transform="translate("+(dx+(h.side||0)).toFixed(1)+"px,"+(dy+(h.fall||0)).toFixed(1)+"px) rotate("+(W?dx*.06+(i%2?.7:-.7):0).toFixed(2)+"deg) scale("+k+")"};
      return h});
    this.th.frame(0)};
  /* jump to a picture without waiting: used for tests, screenshots and rehearsal */
  C.jump=function(events,secs){this.fast=true;var s=this;events.forEach(function(e){s.apply(e)});this.fast=false;if(secs!=null){this.frozen=secs}this.measure()};
  window.SilahCall=Call;window.SilahCall.phrases=phrases;
})();
