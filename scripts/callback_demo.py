"""See an order start her call, on this computer only: no real phone, no real order, nothing sent anywhere.

  uv run python scripts/callback_demo.py      then open http://localhost:8095

Left: the buyer's phone, with the real shop and order pages. Right: a pretend basic phone. The watcher is the real one
(server/calls.py watch); only its last step, ringing through ElevenLabs, is replaced by the pretend phone. The words are the
ones the real agent is given to read, and her answer goes through the real tool. The voice is this Mac's own Arabic voice, not
the ElevenLabs one she would hear, and the buttons stand in for her saying yes or no. Everything is kept in a temporary folder,
deleted at the end. This page is not part of the website.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[0] = str(ROOT)  # in place of scripts/, whose numbers.py would hide Python's own
SELLER, STICKER, PORT = "S-90", "090", int(os.environ.get("PORT", "8095"))

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Pretend call</title>
<link rel="stylesheet" href="/shop/brand/brand.css"><style>
body{margin:0;font-family:"Rubik","Noto Sans Arabic",system-ui,sans-serif;background:var(--palm);color:var(--paper);height:100vh;display:flex;gap:4vw;justify-content:center;align-items:center}
section{height:92vh;display:flex;flex-direction:column;gap:10px}h2{font-size:18px;margin:0;font-weight:600}
iframe{flex:1;width:390px;border:0;border-radius:22px;background:var(--paper)}
.p{flex:1;width:330px;padding:0 28px;border:3px solid var(--sand-light);border-radius:22px;display:flex;flex-direction:column;justify-content:center;gap:16px;text-align:center}
.p h1{font-size:34px;margin:0;line-height:1.15}.p p{margin:0;font-size:17px;line-height:1.45}#ar{font-size:19px;line-height:1.6}.p #en{font-size:15px;opacity:.85}
button{font-family:inherit;font-size:19px;font-weight:600;min-height:56px;border:0;border-radius:18px;background:var(--sand-light);color:var(--palm);cursor:pointer}
.ring h1{animation:j .5s steps(2) infinite}@keyframes j{50%{transform:rotate(-3deg)}}small{opacity:.8;font-size:14px}
</style><section><h2>The buyer's phone</h2><iframe src="/s/090?lang=en" title="The buyer's phone"></iframe></section>
<section><h2>The seller's basic phone (pretend)</h2><div class="p" id="p"><h1 id="h"></h1><p id="ar" lang="ar" dir="rtl"></p><p id="en"></p>
<div id="b" style="display:grid;gap:10px"></div><small>Pretend call: nothing leaves this computer.<br>On a real call she only hears this. The words are shown here for you.</small></div></section><script>
var $=function(i){return document.getElementById(i)},ac,bell,busy=false,list=[],k=0;
function show(h,ar,en,buttons){$("h").textContent=h;$("ar").textContent=ar||"";$("en").textContent=en||"";$("b").innerHTML="";
 (buttons||[]).forEach(function(x){var b=document.createElement("button");b.textContent=x[0];b.onclick=x[1];$("b").appendChild(b)})}
function ding(){if(!ac)return;[0,.5].forEach(function(s){for(var i=0;i<8;i++){var o=ac.createOscillator(),g=ac.createGain(),t=ac.currentTime+s+i*.045;
 o.frequency.value=i%2?1318:1046;g.gain.setValueAtTime(.12,t);g.gain.exponentialRampToValueAtTime(.001,t+.12);o.connect(g);g.connect(ac.destination);o.start(t);o.stop(t+.14)}})}
var voice=new Audio();function speak(t,then){voice.onended=then||null;voice.src="/demo/voice?t="+encodeURIComponent(t);voice.play().catch(function(x){if(x.name==="NotSupportedError")$("en").textContent+=" (No Arabic voice on this computer.)"})}
function post(u,d){return fetch(u,{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(d||{})}).then(function(r){return r.json()})}
function rest(){busy=false;$("p").className="p";show("Waiting for an order","","Order something on the left. This phone rings by itself.")}
function ring(){busy=true;$("p").className="p ring";ding();bell=setInterval(ding,2600);show("Silah is calling…","","An order arrived.",[["Answer",answer]])}
function answer(){clearInterval(bell);$("p").className="p";post("/demo/answer").then(function(r){list=r.orders;k=0;show("On the call",r.hello_ar,r.hello_en);speak(r.hello_ar,function(){next(r.ar,r.en)})})}
function next(ar,en){if(k>=list.length){show("Call ended",ar,en);if(ar)speak(ar);setTimeout(rest,7000);return}
 var o=list[k],a=(ar||"")+" "+o.ar;show("On the call",a,(en||"")+" "+o.en,[["Yes, I can",function(){say("accepted")}],["No",function(){say("declined")}]]);speak(a)}
function say(s,yes){var o=list[k];post("/demo/say",{code:o.code,status:s,yes:!!yes}).then(function(r){var f=document.querySelector("iframe");
 if(!r.done){show("On the call",r.ar,r.en,[["Yes, that is right",function(){say(s,true)}],["No, ask me again",function(){next()}]]);speak(r.ar);return}
 k++; if(/\\/o\\/S90/.test(f.contentWindow.location.pathname))f.contentWindow.location.reload();next(r.ar,r.en)})}
show("Turn the phone on","","A browser plays sound only after a click.",[["Turn on",function(){ac=new (window.AudioContext||window.webkitAudioContext)();rest();
 setInterval(function(){if(!busy)fetch("/demo/state").then(function(r){return r.json()}).then(function(r){if(r.ringing&&!busy)ring()})},700)}]]);
</script></html>"""


def set_up(folder: Path) -> None:
    """The test shop S-90 for a seller with a basic phone, made from the sample shop's own products."""
    os.environ.update(OFFLINE="1", SILAH_SITE="web", SILAH_PRIVATE_DIR=str(folder), SILAH_REGISTRY_PATH=str(folder / "registry.json"),
                      SILAH_CALL_TOKEN_KEY="only for the pretend call " * 2, SILAH_VISITOR_KEY="only for the pretend call")
    for name in ("SILAH_CALLS_LIVE", "ELEVENLABS_API_KEY", "SILAH_PRIVATE_BUCKET", "SILAH_EVENTS_BUCKET"):
        os.environ.pop(name, None)
    (folder / "registry.json").write_text(json.dumps({
        "stickers": {STICKER: SELLER}, "sellers": {SELLER: {"status": "open", "token": "d" * 32, "phone": "+15550000002"}}}), encoding="utf-8")
    shop = json.loads((ROOT / "fixtures/bundle/sellers/S-00.json").read_text(encoding="utf-8"))
    name = {"ar": "دكان صلة التجريبي", **{code: "Silah Trial Shop" for code in shop["stall_name"] if code != "ar"}}
    shop.update(seller_code=SELLER, order_via="silah_call", stall_name=name, stickers=[STICKER])
    (folder / "catalogue").mkdir()
    (folder / "catalogue" / f"{SELLER}.json").write_text(json.dumps(shop, ensure_ascii=False), encoding="utf-8")


def build():
    """The demo's own small app around the real one, and the watcher that rings the pretend phone."""
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse, Response

    from server import agent_tools, call_token, calls, orders, visitor
    from server.app import app as silah

    visitor.MIN_AGE_SECONDS = orders.MIN_VIEW_SECONDS = 0  # the real site wants 30 seconds in the shop first
    calls.MIN_GAP_MINUTES, calls.MAX_CALLS_A_DAY, calls.AWAKE = 0, 1000, ("00:00", "24:00")  # so it can be tried again, at any hour
    calls.TRY_AGAIN = calls.timedelta(0)
    line = {"ringing": False}
    heard: list[dict] = []
    agent = json.loads((ROOT / "m3/elevenlabs/silah-seller-line/agent.json").read_text(encoding="utf-8"))["conversation_config"]
    hello = {"ar": agent["agent"]["first_message"], "en": agent["language_presets"]["en"]["overrides"]["agent"]["first_message"]}

    def dial(seller: str) -> tuple[bool, str]:
        calls.note_call(seller)
        line["ringing"] = True
        return True, "PRETEND CALL: the phone on the page is ringing"

    async def framed(scope, receive, send):
        async def out(message):
            if message["type"] == "http.response.start":  # the site refuses to be shown in a frame; here both sides share a page
                message["headers"] = [h for h in message["headers"] if h[0].lower() not in (b"x-frame-options", b"content-security-policy")]
            await send(message)
        await silah(scope, receive, out)

    demo = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    demo.get("/", response_class=HTMLResponse)(lambda: PAGE)
    demo.get("/demo/state")(lambda: line)

    @demo.get("/demo/voice")
    def voice(t: str) -> Response:
        """The words as sound, made on this Mac (`say`, free). A browser with no Arabic voice reads only the Latin letters."""
        if not shutil.which("say"):
            return Response(status_code=404)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.wav"
            subprocess.run(["say", "-v", "Majed", "-r", "150", "-o", str(out), "--data-format=LEI16@22050"], input=t[:1000], text=True, check=True, timeout=30)
            return Response(out.read_bytes(), media_type="audio/wav")

    @demo.post("/demo/answer")
    def answer() -> dict:
        line["ringing"] = False
        heard.clear()
        token = call_token.mint(SELLER, "orders")
        ar, en = agent_tools.get_seller_orders(token, "ar"), agent_tools.get_seller_orders(token, "en")
        return {"hello_ar": hello["ar"], "hello_en": hello["en"], "ar": ar["say_first"], "en": en["say_first"],
                "orders": [{"code": a["order_code"], "ar": a["say_this"], "en": e["say_this"]} for a, e in zip(ar["orders"], en["orders"])]}

    @demo.post("/demo/say")
    def say(body: dict) -> dict:
        """Her answer, saved the way a real call saves it: the first time Silah only reads the order back, and it is saved after
        her clear yes to that (server/heard.py). `heard` is the conversation the voice service would send."""
        if body.get("yes"):
            heard.append({"role": "user", "message": "نعم"})
        r = agent_tools.set_order_status({"call_token": call_token.mint(SELLER, "orders"), "speaking_with_seller": True,
                                          "order_code": body["code"], "status": body["status"], "she_said_yes": body["status"] == "accepted",
                                          "conversation": json.dumps({"entries": heard}, ensure_ascii=False)})
        if not r["saved"]:
            heard.append({"role": "agent", "tool_results": [{"tool_name": "set_order_status", "result_value": json.dumps(r, ensure_ascii=False)}]})
            heard.append({"role": "agent", "message": r["say_this_ar"]})
        return {"ar": r["say_this_ar"], "en": r["say_this_en"], "done": r["saved"] or bool(r.get("gave_up"))}

    demo.mount("/", framed)
    threading.Thread(target=calls.watch, args=([SELLER],), kwargs={"yes": False, "dial": dial, "sleep": lambda _s: threading.Event().wait(1)},
                     daemon=True).start()
    return demo


if __name__ == "__main__":
    import uvicorn

    with tempfile.TemporaryDirectory() as tmp:
        set_up(Path(tmp))
        print(f"Open http://localhost:{PORT}  (Ctrl+C stops it)", flush=True)
        uvicorn.run(build(), host="127.0.0.1", port=PORT, log_level="warning")
