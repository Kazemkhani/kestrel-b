/* The hall screen. Two separate modes, so a slip of a key can never put the rehearsal over a real call.
   LIVE       /stage#<stage token>   asks GET /api/stage?after=<seq> about once a second; the token travels in a header only.
   REHEARSAL  /stage                 the sample seller, at the pace of her voice note, always labelled.
   Keys, both: M move with the room's microphone, F full screen, A "she answered" (the server cannot know it), X "it did not go through" (live, while ringing).
   Rehearsal: space or R start, 1 to 7 jump to a scene and play on. Live: Shift+R twice within three seconds opens the rehearsal. */
(function(){
  "use strict";
  window.addEventListener("hashchange",function(){location.reload()});          // a live address opened over the rehearsal, or the reverse: start clean
  var D=window.DATA,q=new URLSearchParams(location.search),root=document.querySelector("[data-call]"),audio=document.querySelector("[data-voice]"),mic=null,buf=null,tms=[],voiceAt=null;
  var token=location.hash.slice(1),live=!!token;
  function level(c){
    var n=performance.now();
    if(mic){mic.getByteTimeDomainData(buf);for(var i=0,m=0;i<buf.length;i++)m=Math.max(m,Math.abs(buf[i]-128));return[Math.min(1,m/70),1]}
    if(live&&c.ph_==="talk")return[.3+.3*Math.abs(Math.sin(n/310)*Math.sin(n/1270)),1];       // no sound data in live mode: a calm breath, never a fake voice print
    if(c.ph_==="talk"&&voiceAt!=null){var t=!audio.paused?audio.currentTime:n/1000-voiceAt;
      if(t<0)return[.32+.25*Math.sin(n/90)*Math.sin(n/370),-1];return[D.peaks[Math.floor(t*24)]||0,1]}
    if(c.ph_==="heard"||c.ph_==="yes")return[.24,1];
    if(c.ph_==="back")return[.42+.3*Math.sin(n/110)*Math.sin(n/430),-1];
    return[c.ph_==="open"?.08:.05,1]}
  var call=new window.SilahCall(root,{name:live?"the seller":"Umm Hamad",nameAr:live?"البائعة":"أم حمد",noFace:live,note:live?D.livenote:D.note,langs:D.langs,cur:D.curs,ask:D.asks,sticker:live?"":D.sticker,shop:live?null:"/s/000",level:level,small:innerWidth<800,start:live?"":D.start});
  window.HALL={call:call};
  document.body.classList.add(live?"live":"rehearsal");root.querySelector(".note").setAttribute("data-test","foot");
  if(innerWidth>=800&&document.fonts)setTimeout(function(){document.fonts.load('600 40px "Noto Sans Arabic"',"ے");document.fonts.load('600 40px "Noto Sans"',"Ж")},6000);   // before the network can drop

  /* ---------- rehearsal ---------- */
  var Q=D.prods.map(function(p){return{name_quote:p.name_quote,price_quote:p.price_quote}});
  var P={type:"call_placed",name:"Umm Hamad",name_ar:"أم حمد"},A={type:"call_answered"},H={type:"heard",words_ar:D.words,products:Q},
      R={type:"draft",products:D.prods},Y={type:"published",shop_pages:["/s/000"]};
  var speed=+q.get("speed")||1,T={ring:0,answer:5,voice:7.5,heard:32,draft:35,yes:53};
  function at(s,f){if(s>=0)tms.push(setTimeout(f,s*1000/speed))}
  function stop(){tms.forEach(clearTimeout);tms=[];audio.pause();voiceAt=null}
  function start(from){            // from: seconds into the script, so a scene can be entered in the middle
    if(live)return;stop();from=from||0;call.net(false);
    if(!from)call.apply(P);
    at(T.answer-from,function(){call.apply(A);voiceAt=performance.now()/1000+T.voice-T.answer});
    at(T.voice-from,function(){voiceAt=performance.now()/1000;audio.currentTime=0;audio.playbackRate=speed;audio.play().catch(function(){})});
    at(T.heard-from,function(){voiceAt=null;call.apply(H)});       // she has finished: her words arrive, all at once
    at(T.draft-from,function(){call.apply(R)});                    // a few seconds later: prices checked, seven languages
    at(T.yes-from,function(){call.apply(Y)})}                      // her yes
  function go(s){
    if(live)return;                 // a sample scene can never cover a real call
    stop();call.net(false);call.reset();
    if(s==="idle")return;
    if(s==="ring")return call.jump([P],4);
    if(s==="talk"){call.jump([P,A],21);voiceAt=performance.now()/1000-7;return}
    if(s==="heard"){call.jump([P,A,H,R],43);call.playing=true;call.phase("heard");
      call.products.forEach(function(p,i){if(i>0){p.shown=false;p.li.classList.remove("on","said","priced","noprice");call.th.hang[i].on=false}});
      call.ph=window.SilahCall.phrases(D.words,Q);call.said=0;call.next();call.tm.forEach(clearTimeout);call.tm=[];call.drop(1);
      root.querySelectorAll(".phrase span").forEach(function(x){x.classList.add("on")});var pr=root.querySelector(".pr");if(pr)pr.classList.add("mark");call.frozen=43;call.measure();return}
    if(s==="check")return call.jump([P,A,H],46);
    if(s==="back")return call.jump([P,A,H,R],52);
    if(s==="yes")return call.jump([P,A,H,R,{type:"published",shop_pages:["/s/000"],hold:true}],58);
    if(s==="open")return call.jump([P,A,H,R,Y],61);
    if(s==="noface"){call.jump([{type:"call_placed",name:"The seller",name_ar:"البائعة",no_face:true},A],21);voiceAt=performance.now()/1000-7;return}
    if(s==="two"){call.jump([P,A,{type:"heard",words_ar:D.words.split("ودبس")[0],products:Q.slice(0,2)},{type:"draft",products:D.prods.slice(0,2)}],40);call.apply(H);call.apply(R);return}
    if(s==="twelve"){var a=[],b=[];for(var i=0;i<12;i++){a.push(Q[i%4]);b.push(D.prods[i%4])}return call.jump([P,A,{type:"heard",words_ar:D.words+" +971 000 004 567",products:a},{type:"draft",products:b}],52)}
    if(s==="nosticker")return call.jump([P,A,H,R,{type:"published",shop_pages:[]}],61);
    if(s==="slow"){call.jump([P,A],96);call.sub("slowtalk");call.net(true);return}
    if(s==="again")return call.jump([P,A,{type:"ask_again"}],40);
    if(s==="fail")return call.jump([P,{type:"call_failed"}]);
    if(s==="ended")return call.jump([P,A,H,R,{type:"call_ended"}],55)}
  function scene(n){                // rehearsal keys 1 to 7: ring, talk, words, read back, yes, open, and back to rest
    var k=[null,["ring",0],["talk",T.voice-.1],["words",T.heard-.1],["back",48],["yes",T.yes-.1],["open"],["idle"]][n];if(!k||live)return;
    if(k[0]==="ring")return start(0);if(k[0]==="idle"||k[0]==="open")return go(k[0]);
    stop();call.net(false);call.reset();
    call.jump(k[0]==="talk"||k[0]==="words"?[P,A]:[P,A,H,R]);call.t0=performance.now()/1000-k[1];start(k[1])}

  /* ---------- live ---------- */
  var after=0,fails=0,queue=[],busy=false,waited=0,first=true;
  function drain(){                 // one event at a time: her words are always played before the read-back, and that before her yes
    if(busy)return;var e=queue.shift();if(!e)return;
    if(e.type==="published"&&(call.playing||call.ph_==="heard"&&waited<15)){if(!call.playing)waited++;queue.unshift(e);busy=true;setTimeout(function(){busy=false;drain()},400);return}   // if her prices never arrive, her yes still does
    waited=0;
    call.apply(e);if(e.type==="call_placed"&&e.age)call.t0-=e.age;
    drain()}
  function take(j){
    (j.events||[]).forEach(function(e){if(e.seq<=after)return;after=e.seq;e.age=Math.max(0,(Date.parse(j.now)-Date.parse(e.at))/1000)||0;queue.push(e)});
    if(j.qr)call.o.sticker=j.qr;                                             // drawn by our own server (server/stage.py)
    if(first||queue.length>2||queue.some(function(e){return e.age>12})){   // the screen was opened late, or the network was away: catch up at once, then carry on
      var all=queue.splice(0),pl=all.filter(function(e){return e.type==="call_placed"})[0];if(all.length){call.jump(all);if(pl)call.t0=performance.now()/1000-pl.age}first=false;return}
    drain()}
  function poll(){
    var c=window.AbortController?new AbortController():null,t=setTimeout(function(){if(c)c.abort()},4000);
    fetch("/api/stage?after="+after,{headers:{"X-Silah-Stage":token},cache:"no-store",credentials:"omit",signal:c&&c.signal}).then(function(r){
      if(r.status===403||r.status===404){call.net(false);root.setAttribute("data-link","ended");throw{stop:true}}
      if(!r.ok)throw 0;return r.json()}).then(function(j){clearTimeout(t);fails=0;call.net(false);take(j);setTimeout(poll,1000)})
      .catch(function(x){clearTimeout(t);if(x&&x.stop)return;fails++;if(fails>1)call.net(true);setTimeout(poll,Math.min(4000,1000*fails))})}
  if(live)poll();

  function micOn(){if(mic){mic=null;return}
    navigator.mediaDevices.getUserMedia({audio:true}).then(function(st){var x=new AudioContext(),a=x.createAnalyser();a.fftSize=512;x.createMediaStreamSource(st).connect(a);buf=new Uint8Array(a.fftSize);mic=a}).catch(function(){})}  // loudness only: nothing is recorded, stored or sent
  var asked=-1e9;
  function askRehearsal(){var n=document.querySelector(".ask-reh");
    if(performance.now()-asked<3000){location.hash="";return}                  // the hash change reloads the page
    asked=performance.now();if(!n){n=document.createElement("p");n.className="ask-reh";n.textContent="Press Shift + R again to leave the live call and open the rehearsal.";document.body.appendChild(n)}
    setTimeout(function(){n.remove()},3000)}
  function full(){var f=document.documentElement.requestFullscreen;if(f)f.call(document.documentElement).catch(function(){})}
  function answered(){if(call.ph_!=="ring")return;if(!live)start(T.answer-.01);else call.apply(A)}
  function failed(){if(live&&call.ph_==="ring")call.apply({type:"call_failed"})}
  document.addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;var d=b.dataset;
    if(d.scene){if(!live)scene(+d.scene)}else if("start" in d){if(!live)start()}else if("answered" in d)answered();else if("failed" in d)failed();else if("mic" in d)micOn();else if("full" in d)full();else return;
    var m=b.closest("details");if(m)m.open=false});
  document.addEventListener("keydown",function(e){var k=/^Key[A-Z]$/.test(e.code||"")?e.code.slice(3).toLowerCase():/^Digit\d$/.test(e.code||"")?e.code.slice(5):e.key;   // the key itself, so an Arabic keyboard works too
    if(e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;if(k===" "&&/^(BUTTON|SUMMARY|A)$/.test(e.target.tagName))return;
    if(k==="m")micOn();else if(k==="f")full();else if(k==="a")answered();
    else if(live){if(k==="r"&&e.shiftKey)askRehearsal();if(k==="x")failed();if(k===" ")e.preventDefault()}
    else if(k===" "||k==="r"&&!e.shiftKey){e.preventDefault();start()}else if(/^[1-7]$/.test(k))scene(+k)});
  if(q.get("quiet"))document.body.classList.add("quiet");
  if(!live){if(q.get("state"))go(q.get("state"));if(q.get("play"))start()}
  window.HALL.go=go;window.HALL.start=start;window.HALL.scene=scene;
})();
