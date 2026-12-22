/* The thread: one line between Silah and her. It is the phone line, the voice and the tie in the mark.
   Thread() moves it; voice() plays a voice note along it. No library. */
(function(){
  "use strict";
  var still=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
  var NS="http://www.w3.org/2000/svg";
  function el(n,a,p){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e}

  function Thread(svg){
    this.svg=svg;this.under=el("path",{class:"t-under"},svg);this.over=el("path",{class:"t-over"},svg);
    this.strings=el("g",{class:"t-strings"},svg);this.a={x:0,y:0};this.b={x:100,y:0};
    this.sag=0;this.amp=40;this.lv=0;this.want=0;this.side=1;this.t=0;this.hang=[];this.drawn=1;
  }
  Thread.prototype.set=function(a,b,sag,amp){this.a=a;this.b=b;this.sag=sag;this.amp=amp};
  Thread.prototype.level=function(v,side){this.want=v;if(side)this.side=side};       // side 1: she speaks, -1: Silah
  Thread.prototype.base=function(u){var a=this.a,b=this.b,dx=b.x-a.x,dy=b.y-a.y,L=Math.hypot(dx,dy)||1,s=4*u*(1-u)*this.sag;
    var hor=Math.abs(dx)>Math.abs(dy);return{x:a.x+dx*u+(hor?0:s),y:a.y+dy*u+(hor?s:0),nx:-dy/L,ny:dx/L,L:L}};
  Thread.prototype.wave=function(u,ph){
    var t=this.t,env=Math.pow(Math.sin(Math.PI*u),.55),near=this.side>0?.4+.6*u:1-.6*u,d=this.side>0?1:-1;
    var k=this.base(0).L/(this.amp>60?this.amp*1.55:120);              // the louder the line, the longer its waves
    var w=Math.sin(6.283*(u*k+d*t*1.35)+ph)*.62+Math.sin(6.283*(u*k*2.3+d*t*2.1)+ph*1.7)*.38;
    return env*(near*this.lv*this.amp*w+Math.sin(6.283*(u*1.5+t*.12)+ph)*this.amp*.035)};
  Thread.prototype.at=function(u,ph){var p=this.base(u),w=this.wave(u,ph||0);return{x:p.x+p.nx*w,y:p.y+p.ny*w,dx:p.nx*w,dy:p.ny*w}};
  Thread.prototype.path=function(ph,off){var n=Math.max(40,Math.round(this.base(0).L/14)),d="",i,p,q=null;off=off||0;
    for(i=0;i<=n;i++){p=this.at(i/n,ph);p.y+=off;d+=!q?"M"+p.x.toFixed(1)+" "+p.y.toFixed(1):"Q"+q.x.toFixed(1)+" "+q.y.toFixed(1)+" "+((q.x+p.x)/2).toFixed(1)+" "+((q.y+p.y)/2).toFixed(1);q=p}
    return d+"L"+q.x.toFixed(1)+" "+q.y.toFixed(1)};
  Thread.prototype.u=function(x,y){var a=this.a,b=this.b,dx=b.x-a.x,dy=b.y-a.y;return Math.max(0,Math.min(1,((x-a.x)*dx+(y-a.y)*dy)/(dx*dx+dy*dy||1)))};
  Thread.prototype.frame=function(dt){
    if(still){this.t=.7;this.lv=this.calm||0}else{this.t+=dt;this.lv+=(this.want-this.lv)*(this.want>this.lv?.55:.22)}
    this.under.setAttribute("d",this.path(.55,2));this.over.setAttribute("d",this.path(0,0));
    var s=this.strings,self=this;while(s.childNodes.length>this.hang.length*2)s.removeChild(s.lastChild);
    this.hang.forEach(function(h,i){
      var line=s.childNodes[i*2]||el("path",{class:"t-string"},s),knot=s.childNodes[i*2+1]||el("circle",{class:"t-knot",r:6},s);
      var p=self.at(h.u,0),f=h.free==null?1:h.free,x=h.x+p.dx*.75*f,y=h.y+p.dy*.75*f;
      line.setAttribute("d","M"+p.x.toFixed(1)+" "+p.y.toFixed(1)+"L"+x.toFixed(1)+" "+(y+(h.drop||0)).toFixed(1));
      knot.setAttribute("cx",p.x.toFixed(1));knot.setAttribute("cy",p.y.toFixed(1));
      line.style.opacity=knot.style.opacity=h.on?1:0;
      if(h.move)h.move(p.dx*.75*f,p.dy*.75*f);
    });
  };

  function clock(s){s=Math.max(0,Math.floor(s));return Math.floor(s/60)+":"+("0"+s%60).slice(-2)}

  /* One voice note: .voice with a button, a wave, a range and an <audio>. onseg(i) tells the page what she is saying now. */
  function voice(root,segs,onseg){
    var audio=root.querySelector("audio"),btn=root.querySelector("[data-play]"),range=root.querySelector("input[type=range]"),
        vt=root.querySelector(".vt"),clip=root.querySelector("clipPath rect"),time=root.querySelector("[data-time]"),
        len=parseFloat(root.getAttribute("data-len")),last=-2,raf=0,box=+root.getAttribute("data-box")||300;
    function show(){
      var t=audio.currentTime,f=Math.min(1,t/len),seg=-1;
      vt.style.setProperty("--at",f);clip.setAttribute("width",f*box);
      if(document.activeElement!==range||!range.matches(":active"))range.value=t;
      range.setAttribute("aria-valuetext",clock(t));if(time)time.textContent=clock(audio.paused&&!t?len:t);
      if(segs&&(!audio.paused||t))segs.forEach(function(s,i){if(t>=s[0]-.05&&t<s[1]+.35)seg=i});
      if(audio.paused)seg=-1;
      if(seg!==last){last=seg;if(onseg)onseg(seg)}
      if(!audio.paused)raf=requestAnimationFrame(show)}
    btn.addEventListener("click",function(){
      if(audio.paused){document.querySelectorAll("audio").forEach(function(a){if(a!==audio)a.pause()});audio.play().catch(function(){})}else audio.pause()});
    range.addEventListener("input",function(){audio.currentTime=+range.value;show()});
    audio.addEventListener("play",function(){btn.setAttribute("aria-pressed","true");cancelAnimationFrame(raf);raf=requestAnimationFrame(show)});
    audio.addEventListener("pause",function(){btn.setAttribute("aria-pressed","false");show()});
    audio.addEventListener("ended",function(){audio.currentTime=0;show()});
    show();
    return{seek:function(t){audio.currentTime=t}};
  }
  window.Silah={Thread:Thread,voice:voice,clock:clock,still:still};
})();
