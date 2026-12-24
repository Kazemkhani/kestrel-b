/* The hall screen. Two separate modes, so a slip of a key can never put the rehearsal over a real call.
   LIVE       /stage#<stage token>   asks GET /api/stage?after=<seq> about once a second; the token travels in a header only.
   REHEARSAL  /stage                 the sample seller, at the pace of her voice note, always labelled.
   Keys, both: M move with the room's microphone, F full screen.
   Rehearsal: space or R start, 1 to 7 jump to a scene and play on, S her voice if the browser held it back.
   Live: A "she answered" (the server cannot know it), X "it did not go through" while it rings and "the call ended" after that, until her yes.
   Shift+R twice within three seconds opens the rehearsal in place: nothing is loaded, so it works with no network. */
(function(){
  "use strict";
  window.addEventListener("hashchange",function(){location.reload()});          // a live address opened over the rehearsal, or the reverse: start clean
  var D=window.DATA,q=new URLSearchParams(location.search),root=document.querySelector("[data-call]"),audio=document.querySelector("[data-voice]"),mic=null,buf=null,tms=[],voiceAt=null;
  var token=location.hash.slice(1),live=!!token,link="",call=null,face=null;          // link: "" not asked yet, "ok" the key works, "bad" it does not
  var pres=document.createElement("p");pres.className="pres";pres.setAttribute("role","status");document.body.appendChild(pres);
  function tell(t){if(pres.textContent!==t)pres.textContent=t}                          // one line for the presenter
  /* The rehearsal only: what the sample voice is saying, in small English under the thread. A real seller's words are never captioned. */
  function caption(c){
    if(live||c.ph_!=="talk"||voiceAt==null||c.st)return;
    var t=audio.paused?performance.now()/1000-voiceAt:audio.currentTime,i=-1;if(t<0)return;
    D.caps.forEach(function(x,k){if(t>=x[0])i=k});if(i<0)return;
    var p=c.el.sub.querySelector(".cap");if(!p){c.el.sub.innerHTML='<span class="cap" lang="en" dir="ltr"></span>';p=c.el.sub.firstChild}
    if(p.textContent!==D.caps[i][1])p.textContent=D.caps[i][1]}
  function level(c){
    var n=performance.now();
    caption(c);
    if(mic){mic.getByteTimeDomainData(buf);for(var i=0,m=0;i<buf.length;i++)m=Math.max(m,Math.abs(buf[i]-128));return[Math.min(1,m/70),1]}
    if(live&&c.ph_==="talk")return[.3+.3*Math.abs(Math.sin(n/310)*Math.sin(n/1270)),1];       // no sound data in live mode: a calm breath, never a fake voice print
    if(c.ph_==="talk"&&voiceAt!=null){var t=!audio.paused?audio.currentTime:n/1000-voiceAt;
      if(t<0)return[.32+.25*Math.sin(n/90)*Math.sin(n/370),-1];return[D.peaks[Math.floor(t*24)]||0,1]}
    if(c.ph_==="heard"||c.ph_==="yes")return[.24,1];
    if(c.ph_==="back")return[.42+.3*Math.sin(n/110)*Math.sin(n/430),-1];
    return[c.ph_==="open"?.08:.05,1]}
  /* The line at the foot is a promise about her, so the live one shows only while the server says this key works. */
  function label(c){c.note(!live?D.note:link!=="ok"?null:c.ph_==="idle"?D.waitnote:D.livenote)}
  function build(){
    var photo=root.querySelector(".photo");if(call)call.leave();
    document.body.classList.toggle("live",live);document.body.classList.toggle("rehearsal",!live);
    call=new window.SilahCall(root,{name:live?"the seller":"Umm Hamad",nameAr:live?"البائعة":"أم حمد",noFace:live,note:live?null:D.note,langs:D.langs,cur:D.curs,ask:D.asks,sticker:live?"":D.sticker,shop:live?null:"/s/000",level:level,small:innerWidth<800,start:live?"":D.start,phase:label});
    if(photo)root.querySelector(".photo").replaceWith(photo);                            // the pictures already on this page
    if(face&&!live)root.querySelector(".her img").replaceWith(face);
    root.querySelector(".note").setAttribute("data-test","foot");window.HALL.call=call}
  window.HALL={};build();
  if(live){                                                                             // everything the rehearsal needs, before the network can drop
    face=new Image(520,520);face.alt="";face.src="/shop/art/umm-hamad-face-520.webp";
    fetch(audio.getAttribute("src")).then(function(r){if(!r.ok)throw 0;return r.blob()}).then(function(b){audio.src=URL.createObjectURL(b)}).catch(function(){})}
  if(innerWidth>=800&&document.fonts)setTimeout(function(){[['Noto Sans Arabic',"ے"],['Noto Sans',"Ж"]].forEach(function(f){document.fonts.load('600 40px "'+f[0]+'"',f[1]).catch(function(){})})},6000);   // before the network can drop

  /* ---------- rehearsal ---------- */
  var Q=D.prods.map(function(p){return{name_quote:p.name_quote,price_quote:p.price_quote,said:p.said}});
  var P={type:"call_placed",name:"Umm Hamad",name_ar:"أم حمد"},A={type:"call_answered"},H={type:"heard",products:Q},
      R={type:"draft",products:D.prods},Y={type:"published",shop_pages:["/s/000"]};
  var speed=+q.get("speed")||1,T={ring:0,answer:5,voice:7.5,heard:32,draft:35,yes:53};
  /* Ring ring: two small gongs struck in turn, drawn by code, in time with the phone's two jumps (call.css, every 2.6 s). The rehearsal
     only: in a live call her own phone rings. Made inside the key press or tap, so the browser lets it sound. */
  var ac=null,bell=null;
  function chime(c,out,t){
    [[.06,7],[.56,8]].forEach(function(b){for(var i=0;i<b[1];i++)[[1,1],[2.01,.34],[2.76,.16]].forEach(function(h){
      var o=c.createOscillator(),g=c.createGain(),w=t+(b[0]+i*.045)/speed;o.frequency.value=(i%2?1318:1046)*h[0];
      g.gain.setValueAtTime(0,w);g.gain.linearRampToValueAtTime(h[1],w+.003);g.gain.exponentialRampToValueAtTime(.001,w+.1/h[0]+.03);
      o.connect(g);g.connect(out);o.start(w);o.stop(w+.16)})})}
  function ring(){
    var X=window.AudioContext||window.webkitAudioContext;if(!X)return;
    try{ac=ac||new X();if(ac.state==="suspended")ac.resume();bell=ac.createGain();bell.gain.value=.18;bell.connect(ac.destination);
      for(var k=0;k*2.6+1<T.answer;k++)chime(ac,bell,ac.currentTime+k*2.6/speed)}catch(x){bell=null}}
  function quiet(){if(!bell)return;var b=bell;bell=null;b.gain.setTargetAtTime(0,ac.currentTime,.02);setTimeout(function(){b.disconnect()},150)}
  function at(s,f){if(s>=0)tms.push(setTimeout(f,s*1000/speed))}
  function stop(){tms.forEach(clearTimeout);tms=[];quiet();audio.pause();voiceAt=null;tell("")}
  /* Safari plays a sound late only if it was first started inside a key press or a tap: start it there, silent, and stop it. */
  var open_=false;
  function unlock(){if(open_||live||!audio.paused)return;open_=true;audio.muted=true;var p=audio.play();if(p)p.catch(function(x){if(x&&x.name==="NotAllowedError")open_=false});audio.pause();audio.currentTime=0;audio.muted=false}
  function speak(from){audio.currentTime=from;audio.playbackRate=speed;audio.play().then(function(){tell("")}).catch(function(x){if(!x||x.name!=="AbortError")tell("No sound. Press S to hear her.")})}
  function sound(){if(!live&&voiceAt!=null&&audio.paused)speak(Math.max(0,performance.now()/1000-voiceAt)*speed)}
  function start(from){            // from: seconds into the script, so a scene can be entered in the middle
    if(live)return;stop();from=from||0;call.net(false);
    if(!from){call.apply(P);ring()}
    at(T.answer-from,function(){quiet();call.apply(A);voiceAt=performance.now()/1000+T.voice-T.answer});
    at(T.voice-from,function(){voiceAt=performance.now()/1000;speak(0)});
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
      call.ph=window.SilahCall.phrases(Q);call.said=0;call.next();call.tm.forEach(clearTimeout);call.tm=[];call.drop(1);
      root.querySelectorAll(".phrase span").forEach(function(x){x.classList.add("on")});var pr=root.querySelector(".pr");if(pr)pr.classList.add("mark");call.frozen=43;call.measure();return}
    if(s==="check")return call.jump([P,A,H],46);
    if(s==="back")return call.jump([P,A,H,R],52);
    if(s==="yes")return call.jump([P,A,H,R,{type:"published",shop_pages:["/s/000"],hold:true}],58);
    if(s==="open")return call.jump([P,A,H,R,Y],61);
    if(s==="noface"){call.jump([{type:"call_placed",name:"The seller",name_ar:"البائعة",no_face:true},A],21);voiceAt=performance.now()/1000-7;return}
    if(s==="two"){call.jump([P,A,{type:"heard",products:Q.slice(0,2)},{type:"draft",products:D.prods.slice(0,2)}],40);call.apply(H);call.apply(R);return}
    if(s==="twelve"){var a=[],b=[];for(var i=0;i<12;i++){a.push(Q[i%4]);b.push(D.prods[i%4])}a[0]={name_quote:Q[0].name_quote+" +971 000 004 567",price_quote:Q[0].price_quote};return call.jump([P,A,{type:"heard",products:a},{type:"draft",products:b}],52)}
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
  var after=0,fails=0,queue=[],busy=false,waited=0,first=true,ask=0;
  /* The key was refused: closed, ended, or never right. Nothing of her stays on the wall, and the presenter is told. */
  function lost(){link="bad";queue=[];after=0;fails=0;first=true;waited=0;call.net(false);call.o.sticker="";call.reset();call.who("the seller","البائعة");tell("This key does not work. Open the stage again.")}
  function drain(){                 // one event at a time: her words are always played before the read-back, and that before her yes
    if(busy)return;var e=queue.shift();if(!e)return;
    if(e.type==="published"&&(call.playing||call.ph_==="heard"&&waited<15)){if(!call.playing)waited++;queue.unshift(e);busy=true;setTimeout(function(){busy=false;drain()},400);return}   // if her prices never arrive, her yes still does
    waited=0;
    call.apply(e);if(e.type==="call_placed"&&e.age)call.t0-=e.age;
    drain()}
  function take(j){
    if(link!=="ok"){link="ok";tell("");label(call)}
    if(j.name)call.who(j.name,j.name_ar||j.name);
    (j.events||[]).forEach(function(e){if(e.seq<=after)return;after=e.seq;e.age=Math.max(0,(Date.parse(j.now)-Date.parse(e.at))/1000)||0;queue.push(e)});
    if(j.qr)call.o.sticker=j.qr;                                             // drawn by our own server (server/stage.py)
    if(first||queue.length>2||queue.some(function(e){return e.age>12})){   // the screen was opened late, or the network was away: catch up at once, then carry on
      var all=queue.splice(0),pl=all.filter(function(e){return e.type==="call_placed"})[0];if(all.length){call.jump(all);if(pl)call.t0=performance.now()/1000-pl.age}first=false;return}
    drain()}
  function poll(){
    var mine=ask,c=window.AbortController?new AbortController():null,t=setTimeout(function(){if(c)c.abort()},4000);
    function again(ms){setTimeout(function(){if(mine===ask)poll()},ms)}
    fetch("/api/stage?after="+after,{headers:{"X-Silah-Stage":token},cache:"no-store",credentials:"omit",signal:c&&c.signal}).then(function(r){
      if(r.status===403||r.status===404)return null;if(!r.ok)throw 0;return r.json()}).then(function(j){
        clearTimeout(t);if(mine!==ask)return;if(!j){lost();again(10000);return}      // one refusal in between is not the end: ask again, slowly
        fails=0;call.net(false);take(j);again(1000)})
      .catch(function(){clearTimeout(t);if(mine!==ask)return;fails++;if(fails>1&&link!=="bad")call.net(true);again(link==="bad"?10000:Math.min(4000,1000*fails))})}
  if(live)poll();
  function rehearse(){ask++;live=false;token="";queue=[];history.replaceState(null,"",location.pathname+location.search);tell("");build()}

  function micOn(){if(mic){mic=null;return}
    navigator.mediaDevices.getUserMedia({audio:true}).then(function(st){var x=new AudioContext(),a=x.createAnalyser();a.fftSize=512;x.createMediaStreamSource(st).connect(a);buf=new Uint8Array(a.fftSize);mic=a}).catch(function(){})}  // loudness only: nothing is recorded, stored or sent
  var asked=-1e9;
  function askRehearsal(){var n=document.querySelector(".ask-reh");
    if(performance.now()-asked<3000){if(n)n.remove();rehearse();return}
    asked=performance.now();if(!n){n=document.createElement("p");n.className="ask-reh";n.textContent="Press Shift + R again to leave the live call and open the rehearsal.";document.body.appendChild(n)}
    setTimeout(function(){n.remove()},3000)}
  function full(){var f=document.documentElement.requestFullscreen;if(f)f.call(document.documentElement).catch(function(){})}
  function answered(){if(!live){if(call.ph_==="ring")start(T.answer-.01);return}
    if(call.ph_==="ring"||call.ph_==="idle"&&link==="ok")call.apply(A)}                   // from rest too: a call started by hand leaves no "placed"
  function failed(){if(!live)return;var p=call.ph_;
    if(p==="ring")call.apply({type:"call_failed"});else if(/^(talk|heard|back|again)$/.test(p))call.apply({type:"call_ended"})}
  document.addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;var d=b.dataset;unlock();
    if(d.scene){if(!live)scene(+d.scene)}else if("start" in d){if(!live)start()}else if("answered" in d)answered();else if("failed" in d)failed();else if("sound" in d)sound();else if("mic" in d)micOn();else if("full" in d)full();else return;
    var m=b.closest("details");if(m)m.open=false});
  document.addEventListener("keydown",function(e){var k=/^Key[A-Z]$/.test(e.code||"")?e.code.slice(3).toLowerCase():/^Digit\d$/.test(e.code||"")?e.code.slice(5):e.key;   // the key itself, so an Arabic keyboard works too
    if(e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;if(k!=="s")unlock();if(k===" "&&/^(BUTTON|SUMMARY|A)$/.test(e.target.tagName))return;
    if(k==="m")micOn();else if(k==="f")full();else if(k==="a")answered();
    else if(live){if(k==="r"&&e.shiftKey)askRehearsal();if(k==="x")failed();if(k===" ")e.preventDefault()}
    else if(k===" "||k==="r"&&!e.shiftKey){e.preventDefault();start()}else if(k==="s")sound();else if(/^[1-7]$/.test(k))scene(+k)});
  if(q.get("quiet"))document.body.classList.add("quiet");
  if(!live){if(q.get("state"))go(q.get("state"));if(q.get("play"))start()}
  window.HALL.chime=chime;window.HALL.go=go;window.HALL.start=start;window.HALL.scene=scene;
})();
