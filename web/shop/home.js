/* Home (the final design, 23 Dec 2026): press play and hear the sample seller make her shop. Her voice note is a recording, so here her words can
   appear as she says them. Same picture and same code as the hall screen. */
(function(){
  "use strict";
  var D=window.DATA,$=function(s){return document.querySelector(s)},hero=$("[data-hero]"),box=$("[data-live]"),audio=$("[data-voice]"),call=null,raf=0,ending=0;
  document.addEventListener("click",function(e){var d=$(".lang[open]");if(d&&!d.contains(e.target))d.removeAttribute("open")});
  function level(c){if(c.ph_==="talk"||c.ph_==="heard"){return[audio.paused?0.05:D.peaks[Math.floor(audio.currentTime*24)]||0,1]}return[.06,1]}
  var LINES=D.segs.reduce(function(a,s){var l=a[a.length-1];if(l&&l.id===s[3]&&s[3])l.parts.push(s);else a.push({id:s[3],parts:[s]});return a},[]);
  /* what she is saying, in one small quiet line under the picture: the same caption as the hall screen's */
  function caption(t){var w="";D.caps.forEach(function(x){if(t>=x[0])w=x[1]});if(!w||call.ph_!=="heard")return;
    var p=call.el.sub.querySelector(".cap");if(!p){call.el.sub.innerHTML='<span class="cap" lang="en" dir="ltr"></span>';p=call.el.sub.firstChild}
    if(p.textContent!==w)p.textContent=w}
  function words(t){
    caption(t);var L=null,i;LINES.forEach(function(x){if(t>=x.parts[0][0]-.05)L=x});
    if(!L)return;if(call.cur!==L){call.cur=L;var p=D.prods.filter(function(p,i){return D.prods[i].id===L.id})[0],html="";
      L.spans=[];L.parts.forEach(function(s){var w=s[2].split(" "),pq=p&&p.price_quote?p.price_quote.split(" "):[],k=pq.length?s[2].replace(/[،.]/g,"").indexOf(p.price_quote):-1,off=0,open=false;
        w.forEach(function(v,j){var inq=k>=0&&off>=k,st=s[0]+(s[1]-s[0])*(j/w.length);off+=v.length+1;if(inq&&!open){html+='<span class="pr">';open=true}html+="<span>"+v+"</span> ";L.spans.push(st)});
        if(open)html+='</span>'});
      call.el.say.innerHTML='<p class="phrase" lang="ar" dir="rtl">'+html.replace(/،<\/span>\s*(?=<)/g,"،</span><br>")+"</p>";call.nodes=Array.prototype.filter.call(call.el.say.querySelectorAll(".phrase span"),function(n){return!n.classList.contains("pr")});L.done=false}
    call.nodes.forEach(function(n,i){if(t>=L.spans[i])n.classList.add("on")});
    if(L.id&&!L.done&&t>=L.parts[L.parts.length-1][1]-.15){L.done=true;var pr=call.el.say.querySelector(".pr");if(pr)pr.classList.add("mark");
      var i=D.prods.map(function(p){return p.id}).indexOf(L.id);call.products[i].value=D.prods[i].price.value;call.drop(i);setTimeout(function(){call.fly(pr,i)},420)}}
  function loop(){if(audio.paused||!call)return;words(audio.currentTime);raf=requestAnimationFrame(loop)}
  var x=$("[data-pause]");x.addEventListener("click",function(){if(audio.paused){audio.play();}else audio.pause()});
  audio.addEventListener("play",function(){x.hidden=false;x.setAttribute("aria-pressed","true");cancelAnimationFrame(raf);raf=requestAnimationFrame(loop)});audio.addEventListener("pause",function(){x.setAttribute("aria-pressed","false")});
  function hear(){
    box.hidden=false;clearTimeout(ending);LINES.forEach(function(l){l.done=false});
    if(!call)call=new window.SilahCall(box,{name:"Umm Hamad",nameAr:"أم حمد",note:D.note,langs:D.langs,cur:D.curs,ask:D.asks,shop:"/s/000?lang="+D.lang,level:level,small:true,slowTalk:999});
    call.el.go.textContent=$("[data-test=home-shop]").textContent.trim();   // her shop's button, in the page's language
    call.reset();call.cur=null;call.apply({type:"call_placed"});call.apply({type:"call_answered"});
    call.products=D.prods.map(function(p){return{name_quote:p.name_quote,price_quote:p.price_quote,names:p.names,value:undefined}});call.build();call.phase("heard");
    audio.currentTime=0;audio.play().then(function(){hero.setAttribute("tabindex","-1");hero.focus({preventScroll:true});loop()}).catch(function(){box.hidden=x.hidden=true});   // no sound, no show: back to the button
    hero.scrollIntoView({block:"nearest"})}
  audio.addEventListener("ended",function(){x.hidden=true;call.apply({type:"draft",products:D.prods});ending=setTimeout(function(){call.apply({type:"published",shop_pages:["/s/000"]})},3200)});
  $("[data-hear]").addEventListener("click",hear);
  // One price, tied to the words that made it.
  var tie=$("[data-tie]");
  function cord(){var b=tie.querySelector(".says b").getBoundingClientRect(),p=tie.querySelector(".price-line b").getBoundingClientRect(),t=tie.getBoundingClientRect(),wide=innerWidth>=900,
      x1=b.left+b.width/2-t.left,y1=b.bottom-t.top,rtl=document.documentElement.dir==="rtl",x2=(wide?(rtl?p.right+26:p.left-26):p.left+p.width*.36)-t.left,y2=(wide?p.top+p.height/2:p.top+2)-t.top,my=(y1+y2)/2,
      e=tie.querySelector(".shows").getBoundingClientRect(),g=(rtl?e.right+24:e.left-24)-t.left;   // on a laptop the cord goes round her sentence, never across it
      tie.querySelector(".cord path").setAttribute("d",wide?"M"+x1+" "+(y1+3)+"C"+x1+" "+(y1+64)+" "+g+" "+(y1+64)+" "+g+" "+(y1-24)+"S"+g+" "+y2+" "+x2+" "+y2:"M"+x1+" "+y1+"C"+x1+" "+(my+18)+" "+x2+" "+(my-22)+" "+x2+" "+y2);
      var c=tie.querySelector(".cord circle");c.setAttribute("cx",x2);c.setAttribute("cy",y2)}
  cord();addEventListener("resize",cord);if(document.fonts)document.fonts.ready.then(cord);
  if(!window.Silah.still&&"IntersectionObserver" in window){tie.classList.add("wait");
    var io=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){io.disconnect();tie.classList.add("go");requestAnimationFrame(function(){tie.classList.remove("wait")})}})},{threshold:.6});io.observe(tie.querySelector(".price-line"))}
  window.HOMECALL={hear:hear,get call(){return call}};
})();
