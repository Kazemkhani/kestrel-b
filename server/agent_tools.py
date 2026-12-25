"""The Silah seller line's server tools (docs/PHONE-ROUTE.md P1 and P3).

The ElevenLabs agent (m3/elevenlabs/silah-seller-line/) calls these as webhooks during a call:

  POST /api/agent/tools/create_draft_shop   her words and the agent's pointers into them -> a draft shop,
                                             through onboard.pipeline (same checks, same read-back)
  POST /api/agent/tools/publish_shop        only with her yes and the hash of the read-back she heard
  GET  /api/agent/tools/get_seller_orders   her waiting requests, with the sentence to say for each
  POST /api/agent/tools/set_order_status    her answer for one request: accepted, changed or declined
  GET  /api/agent/tools/get_seller_morning_line   her morning line (m3/AGENT.md section 4)
  POST /api/agent/tools/stop_calls          she asked not to be called again: no call is due or placed after it

Every tool needs the header X-Silah-Agent-Key equal to SILAH_AGENT_TOOL_KEY (a workspace secret in
ElevenLabs, never in the repository). With no key set the tools are off (503), so nothing answers by
accident. The seller comes only from the server-signed call token (dynamic variable call_token, server/call_token.py),
minted when the call is placed or started for her; a raw seller_code in a request is ignored.
Nothing here logs a value: no words, no number, no name.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import re
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server import call_token, catalogue, cloud, private_store, registry, stage

ROOT = Path(__file__).resolve().parent.parent
UAE = timezone(timedelta(hours=4))
HEADER = "x-silah-agent-key"
CONTACTS = ("whatsapp", "silah_call")
STALL_KINDS = ("dates", "food", "craft", "other")
SAY_LANGS = ("ar", "en")
SELLER_CODE = re.compile(r"^S-\d\d\Z")
log = logging.getLogger("silah.agent_tools")
# How long a call waits for the six translations. Cloud Run ends a request at 30 seconds (scripts/deploy.sh) and
# the agent's tool gives up at 30 (create_draft_shop.webhook.json), so the wait ends well before both: she always
# gets her Arabic read-back and a true sentence about the languages, never a dead line. Why this and not a longer
# request: docs/DEPLOY.md, "Slow translation".
TRANSLATE_SECONDS = 22.0
DEFAULT_MARKET = {"name_ar": "الظفرة", "name_en": "Al Dhafra", "town": ""}


class ToolError(Exception):
    def __init__(self, status: int, error: str, **facts):
        super().__init__(error)
        self.status = status
        self.error = error
        self.facts = facts  # what is true all the same, for the agent to tell her


def check_key(given: str | None) -> None:
    expected = os.environ.get("SILAH_AGENT_TOOL_KEY") or ""
    if len(expected) < 24:
        raise ToolError(503, "the seller line's tools are not switched on")
    if not given or not hmac.compare_digest(expected.encode(), given.encode()):
        raise ToolError(401, "not allowed")


def _caller(token: str | None, purposes: tuple[str, ...], *, registered: bool = True) -> str:
    """The seller this call is about, from the server-signed call token alone (server/call_token.py). A raw
    seller_code from the caller is never trusted. She must be in the private registry and open."""
    try:
        seller = call_token.verify(token, purposes)
    except call_token.BadToken as exc:
        raise ToolError(403, str(exc)) from None
    if registered and registry.status_for(seller) != "open":
        raise ToolError(403, "this seller is not open in the registry")
    return seller


def _lang(lang: str | None) -> str:
    return lang if lang in SAY_LANGS else "ar"


def _now_iso() -> str:
    return datetime.now(UAE).replace(microsecond=0).isoformat()


def _today() -> str:
    return datetime.now(UAE).date().isoformat()


# ---------- P1: a shop from one call ----------

def usable(answer, fields: dict) -> dict:
    """The part of a translation answer the pipeline can read: {language: {field: words}}. The model is asked for
    that shape and may still send another; whatever does not fit is dropped, so it can never lose her draft."""
    if not isinstance(answer, dict):
        return {}
    kept = {lang: {k: v for k, v in words.items() if k in fields and isinstance(v, str)}
            for lang, words in answer.items() if isinstance(words, dict)}
    return {lang: words for lang, words in kept.items() if words}


class _SafeModels:
    """The language models behind the pipeline. Only translation is used on the phone path (the agent
    already pointed at her words). A translation that fails, is refused by the spending cap or takes too long
    leaves the shop in Arabic; `outcome` says which, and the tool's answer tells the agent (say_languages)."""

    stt_model = "phone call (ElevenLabs agent, Silah seller line)"

    def __init__(self, inner):
        self.inner = inner
        self.text_model = getattr(inner, "text_model", "stub")
        self.outcome = "not_asked"  # then: done, failed, spend_stopped or timed_out

    def transcribe(self, *_):  # never used on the phone path
        raise RuntimeError("no audio on the phone path")

    def structure(self, *_):
        raise RuntimeError("the agent structures the call")

    def translate(self, fields: dict) -> dict:
        from onboard.providers import SpendCapReached

        box: dict = {}

        def work() -> None:
            try:
                box["got"] = usable(self.inner.translate(fields), fields)
            except SpendCapReached as exc:
                box["error"] = ("spend_stopped", type(exc).__name__)
            except Exception as exc:  # noqa: BLE001 - the shop stays in Arabic; the answer says so
                box["error"] = ("failed", type(exc).__name__)

        # A thread of its own, so the wait has a hard end. If it is abandoned it still settles its cost.
        thread = threading.Thread(target=work, name="silah-translate", daemon=True)
        thread.start()
        thread.join(TRANSLATE_SECONDS)
        if box.get("got"):
            self.outcome = "done"
            return box["got"]
        if "got" in box:  # the model answered, but not in a shape that holds a translation
            box["error"] = ("failed", "no usable translation in the answer")
        self.outcome, why = box.get("error") or ("timed_out", f"over {TRANSLATE_SECONDS:g} seconds")
        log.warning("translation %s (%s): the shop stays in Arabic", self.outcome, why)  # never her words
        return {}


LANGUAGE_NAMES = {
    "ar": ("العربية", "Arabic"), "en": ("الإنجليزية", "English"), "hi": ("الهندية", "Hindi"),
    "ur": ("الأردية", "Urdu"), "ml": ("المليالامية", "Malayalam"), "ru": ("الروسية", "Russian"),
    "zh": ("الصينية", "Chinese"),
}


def complete_languages(shop: dict) -> list[str]:
    """The languages in which nothing on her page is missing. The page counts a language once the product names are
    there and shows Arabic for the rest; what she is told must be stricter, so every field she has in Arabic
    (her shop's name, the description, delivery, each name and unit) must be there too."""
    fields = [shop.get("stall_name"), shop.get("description"), shop.get("delivery")]
    for p in shop.get("products") or []:
        fields += [p.get("names"), p.get("unit_label")]
    spoken = [f for f in fields if f and f.get("ar")]
    return [code for code in shop["languages"] if all(f.get(code) for f in spoken)]


def languages_report(languages: list[str]) -> dict:
    """Which languages her page really has, and a true sentence for the agent to say in Arabic or English."""
    live = [code for code in LANGUAGE_NAMES if code in languages]
    missing = [code for code in LANGUAGE_NAMES if code not in live]
    if not missing:
        ar, en = "صفحتك بسبع لغات.", "Your page is in seven languages."
    elif live == ["ar"]:
        ar = "صفحتك بالعربية فقط الآن. اللغات الثانية ليست جاهزة بعد."
        en = "Your page is in Arabic only for now. The other languages are not ready yet."
    else:
        names_ar, names_en = [LANGUAGE_NAMES[c][0] for c in live], [LANGUAGE_NAMES[c][1] for c in live]
        ar = "صفحتك الآن بهذه اللغات فقط: " + " و".join(names_ar) + ". اللغات الثانية ليست جاهزة بعد."
        en = ("Your page is in these languages only for now: " + ", ".join(names_en[:-1]) + " and " + names_en[-1]
              + ". The other languages are not ready yet.")
    return {"languages": live, "languages_missing": missing, "all_seven_languages": not missing,
            "say_languages_ar": ar, "say_languages_en": en}


def live_models():
    from onboard import providers

    return providers.Live()


MODELS = {"factory": live_models}  # tests replace the factory with a stub


def _quote(x) -> str | None:
    return x.strip()[:200] if isinstance(x, str) and x.strip() else None


def create_draft_shop(body: dict) -> dict:
    from onboard import pipeline

    seller = _caller(body.get("call_token"), ("shop",))
    contact = body.get("contact")
    if contact not in CONTACTS:
        raise ToolError(400, "contact must be whatsapp or silah_call")
    stall_kind = body.get("stall_kind") if body.get("stall_kind") in STALL_KINDS else "other"
    products = body.get("products")
    if not isinstance(products, list) or not products:
        raise ToolError(400, "products must list what she sells")
    raw = {
        "stall_name_quote": _quote(body.get("stall_name_quote")),
        "description_ar": _quote(body.get("description_quote")),
        "delivery_quote": _quote(body.get("delivery_quote")),
        "products": [
            {"name_quote": _quote(p.get("name_quote")), "unit_quote": _quote(p.get("unit_quote")),
             "price_quote": _quote(p.get("price_quote")), "slug": _quote(p.get("slug_en"))}
            for p in products[:pipeline.MAX_PRODUCTS] if isinstance(p, dict)
        ],
    }
    stage.heard(seller, str(body.get("words_ar") or ""), raw["products"])  # only while her stage is open; never raises
    market = registry.market_for(seller) or DEFAULT_MARKET
    models = _SafeModels(MODELS["factory"]())
    try:
        with tempfile.TemporaryDirectory(prefix="silah-call-") as work:
            draft = pipeline.make_draft_from_call(
                seller_code=seller, words_ar=str(body.get("words_ar") or "")[:4000], raw=raw,
                models=models, market=market, stall_kind=stall_kind, date=_today(),
                work_dir=Path(work), standin=False, order_via=contact,
            )
    except pipeline.OnboardError as exc:
        stage.note(seller, "ask_again")
        raise ToolError(422, str(exc)) from None
    private_store.put(f"drafts/{seller}.json", {"draft": draft, "stored_at": _now_iso()})
    stage.draft(seller, draft)
    lang = _lang(body.get("lang"))
    ask = [p["names"].get(lang) or p["names"]["ar"] for p in draft["products"] if p["price"]["value"] is None]
    return {
        "tool": "create_draft_shop", "ok": True, "seller": seller,
        "read_back": draft["read_back_ar"] if lang == "ar" else draft["read_back_en"],
        "read_back_sha256": draft["read_back_sha256"],
        "products_heard": len(draft["products"]),
        "ask_price_for": ask,
        **languages_report(complete_languages(draft)),
        "translation": models.outcome,
        "next": "Read read_back to her word for word, then say say_languages_ar (or say_languages_en) as it is: never "
                "name another language or number of languages. Publish only if she says yes, passing read_back_sha256.",
    }


def publish_shop(body: dict) -> dict:
    from onboard import pipeline

    seller = _caller(body.get("call_token"), ("shop",))
    if body.get("seller_said_yes") is not True:
        raise ToolError(400, "publish only after she says yes to the read-back")
    sha = str(body.get("read_back_sha256") or "")
    stored, version = private_store.read(f"drafts/{seller}.json")
    if not stored or stored["draft"].get("read_back_sha256") != sha:
        # The same publish sent again after its reply was lost: the page she said yes to is online, so say so.
        live = _live_entry(seller)
        if sha and live and live.get("status") == "open" and (live.get("made_by") or {}).get("read_back_sha256") == sha:
            return _published(seller, live)
    if not stored:
        raise ToolError(404, "no draft for this seller: make the draft first")
    draft = stored["draft"]
    try:
        with tempfile.TemporaryDirectory(prefix="silah-call-") as work:
            (Path(work) / "media").mkdir()  # a call keeps no audio and no photo
            entry = pipeline.publish(draft, approve=True, sha=sha, keep_photos=True,
                                     private_dir=private_store.local_root(), work_dir=Path(work))
    except pipeline.NotApproved:
        raise ToolError(409, "this is not the draft she heard: make the read-back again") from None
    except Exception as exc:  # noqa: BLE001 - nothing was put online: the agent must hear that, not a blank error
        log.warning("a shop was not published (%s)", type(exc).__name__)
        raise private_store.StoreUnavailable(type(exc).__name__) from None
    catalogue.remember(seller, dict(entry, fixture=False))
    try:
        private_store.delete(f"drafts/{seller}.json", version)
    except cloud.Conflict:
        pass  # a newer draft of hers is waiting for her yes: leave it
    except private_store.StoreUnavailable as exc:  # her page is online: never tell her it is not
        log.warning("a published draft was not deleted (%s)", exc)
    return _published(seller, entry)


def _live_entry(seller: str) -> dict | None:
    """Her page as it is online now, past the cache."""
    if os.environ.get("OFFLINE") == "1":
        return catalogue.seller(seller)
    try:
        return catalogue.read_now(seller)[0]
    except Exception as exc:  # noqa: BLE001
        raise private_store.StoreUnavailable(type(exc).__name__) from None


def _published(seller: str, entry: dict) -> dict:
    stickers = registry.stickers_for(seller)
    spoken = languages_report(complete_languages(entry))
    done_ar = "تم. صفحة دكانك صارت على الإنترنت." if stickers else "تم. فريق صلة يربط ملصقاتك بصفحتك قريبا."
    done_en = "Done. Your shop page is online." if stickers else "Done. The Silah team will tie your stickers to your page soon."
    stage.note(seller, "published", shop_pages=[f"/s/{n}" for n in stickers], languages=spoken["languages"])
    return {
        "tool": "publish_shop", "ok": True, "seller": seller,
        "shop_pages": [f"/s/{n}" for n in stickers],
        **spoken,
        "order_via": entry.get("order_via"),
        "say_this_ar": f"{done_ar} {spoken['say_languages_ar']}",
        "say_this_en": f"{done_en} {spoken['say_languages_en']}",
        "next": "Say say_this_ar (or say_this_en) in full: it names the languages her page really has.",
    }


# ---------- P3: her requests, and her answers ----------

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _num(value, lang: str) -> str:
    text = f"{value:g}" if isinstance(value, float) else str(value)
    return text.translate(AR_DIGITS) if lang == "ar" else text


def _item(o: dict, amount: int, lang: str) -> str:
    """The item, the amount and the price, as they are read to her."""
    name = (o.get("product_names") or {}).get(lang) or (o.get("product_names") or {}).get("ar") or o["product_id"]
    unit = (o.get("unit_label") or {}).get(lang) or ""
    price = o.get("price_value")
    if lang == "ar":
        return (f"{_num(amount, 'ar')} من {name}" + (f"، {unit}" if unit else "")
                + (f"، السعر {_num(price, 'ar')} درهم للواحد" if price is not None else ""))
    return f"{amount} of {name}" + (f", {unit}" if unit else "") + (f", {price:g} dirhams each" if price is not None else "")


def say_order(o: dict, lang: str, index: int) -> str:
    """One request, in words that suit a man or a woman. The order code is not read out: the buyer has it. index 0: her only
    one, so it has no number ("request one, two boxes" is hard to follow by ear)."""
    if lang == "ar":
        return (f"الطلب {_num(index, 'ar')}: " if index else "") + f"{_item(o, o['quantity'], 'ar')}. نأكد الطلب؟"
    return (f"Request {index}: " if index else "") + f"{_item(o, o['quantity'], 'en')}. Can you do it?"


def get_seller_orders(token: str | None, lang: str | None) -> dict:
    from server import orders

    seller = _caller(token, ("orders", "morning"))
    lang = _lang(lang)
    waiting = orders.waiting_for(seller, limit=orders.READ_MAX)
    items = [{"order_code": o["order_code"], "quantity": o["quantity"],
              "product": (o.get("product_names") or {}).get(lang) or o["product_id"],
              "say_this": say_order(o, lang, i if len(waiting) > 1 else 0)} for i, o in enumerate(waiting, start=1)]
    n = len(items)
    if lang == "ar":
        head = ("ما عندك طلبات جديدة اليوم." if not n else "عندك طلب جديد واحد ينتظر جوابك." if n == 1
                else "عندك طلبين جداد ينتظرون جوابك." if n == 2 else f"عندك {_num(n, 'ar')} طلبات جديدة تنتظر جوابك.")
    else:
        head = (f"You have {n} new request{'' if n == 1 else 's'} waiting for your answer." if n
                else "You have no new requests today.")
    return {"tool": "get_seller_orders", "ok": True, "seller": seller, "count": len(items), "say_first": head,
            "orders": items, "runner": registry.runner_for_seller(seller) is not None,
            "rule": "Read each request, then ask her. Only her own yes may be passed as accepted."}


def _first_answer(record: dict) -> dict:
    """What stands when she gives a second, different answer: the true sentence to tell her, and the facts."""
    n = record.get("quantity_accepted")
    if record["status"] == "declined":
        ar, en = "هذا الطلب مسجل عندنا أنه غير مقبول.", "This request is already recorded as one you cannot do."
    else:
        ar = f"هذا الطلب مسجل عندنا بالموافقة على {_num(n, 'ar')}."
        en = f"This request is already recorded: you said yes to {n}."
    return {"recorded_status": record["status"], "recorded_quantity": n,
            "say_this_ar": ar + " جوابك الجديد ما تسجل.", "say_this_en": en + " Your new answer was not recorded.",
            "next": "Say say_this_ar (or say_this_en) to her as it is. Never say her new answer was recorded."}


def _not_heard(seller: str, code: str, status: str, quantity: int | None, conversation) -> dict | None:
    """What to say to her instead of saving, when the conversation does not hold the read-back and her clear answer
    (server/heard.py). None: go on. A request that is not hers, not waiting, or an amount that cannot be is refused later."""
    from server import heard, orders

    o = orders.get(code) if orders.ORDER_CODE.match(code) else None
    if not o or o["seller_code"] != seller or not orders.is_waiting(o):
        return None
    amount = quantity if status == "changed" else o["quantity"]
    if status == "changed" and not (amount and 1 <= amount < o["quantity"]):
        return None
    sentences = {f"say_this_{lang}": _read_back(o, amount, lang, status == "declined") for lang in READ_BACK}
    price = o.get("price_value")
    known = {float(amount)} | ({float(price)} if price is not None else set())
    if heard.agreed(conversation, code, list(sentences.values()), known, status, float(amount)):
        return None
    unsaved = {"tool": "set_order_status", "ok": True, "saved": False, "order_code": code}
    if heard.times_asked(conversation, code) >= heard.MAX_ASKS:  # no "answer" here: no yes can belong to these words
        return {**unsaved, "gave_up": True,
                "say_this_ar": "ما سمعت الجواب زين. ما سجلت شي، والطلب باقي ينتظر. فريق صلة يتواصل بخصوصه.",
                "say_this_en": "I could not hear the answer well. Nothing is saved and the request is still waiting. The Silah team will follow up.",
                "next": "Say say_this_ar (or say_this_en) in her language, then go on to the next request or say goodbye. Do not call this tool for this request again."}
    if heard.reworded(conversation, code, list(sentences.values()), known, status, float(amount)):  # her yes was clear: the agent changed the sentence
        return {**unsaved, "answer": status, "quantity": amount, "why": "read_back_not_word_for_word", **sentences,
                "next": "NOTHING IS SAVED YET. Her yes was clear, but your last words were not the say_this sentence word for word, so it cannot be saved. "
                        "Say the say_this of her language again EXACTLY as it is written here: every word, name and numeral, even if a word looks odd. "
                        "Do not tidy, translate, shorten or reorder it, and add nothing after it. Then stop and wait for her answer. "
                        "Only after her clear yes, call set_order_status again with the same answer."}
    return {**unsaved, "answer": status, "quantity": amount, **sentences,
            "next": "NOTHING IS SAVED YET. Say the say_this of her language exactly as it is, with its numerals: change no word and add none after it, "
                    "or it cannot be saved. Then stop and wait for her answer. "
                    "Only after her clear yes, call set_order_status again with the same answer. If she changes anything, call it with her new answer."}


# (a yes, a no, the price, the question), for the read-back before anything is saved. Machine translated apart from English.
READ_BACK = {
    "ar": ("للتأكيد: {n} من {name}", "للتأكيد، نرفض هذا الطلب: {n} من {name}", "، السعر {p} درهم للواحد", ". صح؟"),
    "en": ("To confirm: {name}. Amount: {n}", "To confirm, you cannot do this request: {name}. Amount: {n}", ". Price: {p} dirhams each", ". Is that right?"),
    "ur": ("تصدیق کے لیے: {n} {name}", "تصدیق کے لیے، اس آرڈر سے انکار: {n} {name}", "، قیمت {p} درہم فی عدد", "۔ ٹھیک ہے؟"),
    "hi": ("पक्का करने के लिए: {n} {name}", "पक्का करने के लिए, यह ऑर्डर मना: {n} {name}", ", कीमत {p} दिरहम हर एक की", "। सही है?"),
    "ml": ("ഉറപ്പിക്കാൻ: {n} {name}", "ഉറപ്പിക്കാൻ, ഈ ഓർഡർ നിരസിക്കുന്നു: {n} {name}", ", വില ഓരോന്നിനും {p} ദിർഹം", ". ശരിയാണോ?"),
}


def _read_back(o: dict, amount: int, lang: str, refuse: bool) -> str:
    yes, no, price, question = READ_BACK[lang]
    names, unit = o.get("product_names") or {}, (o.get("unit_label") or {}).get(lang)
    name = (names.get(lang) or names.get("ar") or o["product_id"]) + (("، " if lang in ("ar", "ur") else ", ") + unit if unit else "")
    p = o.get("price_value")
    return (no if refuse else yes).format(n=_num(amount, lang), name=name) + (price.format(p=_num(p, lang)) if p is not None else "") + question


def set_order_status(body: dict) -> dict:
    from server import orders

    seller = _caller(body.get("call_token"), ("orders", "morning"))
    status = body.get("status")
    if status not in orders.ANSWERS:
        raise ToolError(400, "status must be accepted, changed or declined")
    if body.get("speaking_with_seller") is not True:  # a worker or relative on her phone cannot answer for her
        raise ToolError(400, "only the seller herself may answer: ask whether you are speaking with her")
    if status in ("accepted", "changed") and body.get("she_said_yes") is not True:
        raise ToolError(400, "accepted or changed needs her own yes (she_said_yes true)")
    quantity = body.get("quantity")
    if isinstance(quantity, str) and quantity.strip().isdecimal():
        quantity = int(quantity)
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        quantity = None
    unheard = _not_heard(seller, str(body.get("order_code") or ""), status, quantity, body.get("conversation"))
    if unheard:
        return unheard
    note = body.get("pickup_note")
    runner_wanted = body.get("runner_wanted") is True
    runner = registry.runner_for_seller(seller) if runner_wanted else None
    try:
        record = orders.answer(seller_code=seller, code=str(body.get("order_code") or ""), status=status,
                               quantity=quantity, runner_wanted=runner_wanted,
                               pickup_note=note if isinstance(note, str) else None, runner=runner)
    except orders.OrderError as exc:
        if exc.reason == "already_answered":
            raise ToolError(409, "already_answered: her first answer stands and this one was not recorded",
                            **_first_answer(exc.record)) from None
        if exc.reason == "expired":
            raise ToolError(409, "expired: this request is too old and no longer waits for her answer",
                            say_this_ar="هذا الطلب قديم وما عاد ينتظر جوابك. ما تسجل شي.",
                            say_this_en="This request is too old and no longer waits for your answer. Nothing was recorded.",
                            next="Say say_this_ar (or say_this_en) to her as it is, then go on.") from None
        raise ToolError(404 if exc.reason == "not_found" else 400, exc.reason) from None
    if status == "declined":
        say_ar, say_en = "تمام، نبلغ المشتري بلطف.", "All right, we will tell the buyer politely."
    elif record.get("runner"):
        say_ar, say_en = "تمام، سجلنا موافقتك، وواحد من شباب صلة يمر ياخذ الطلب.", "Noted. A Silah Runner will come to collect it."
    else:
        say_ar, say_en = "تمام، سجلنا موافقتك ونبلغ المشتري.", "Noted. We will tell the buyer."
    return {"tool": "set_order_status", "ok": True, "saved": True, "order_code": record["order_code"], "status": record["status"],
            "quantity_accepted": record["quantity_accepted"], "runner_assigned": record.get("runner") is not None,
            "say_this_ar": say_ar, "say_this_en": say_en,
            "next": "Say say_this_ar (or say_this_en) to her now, in her language. Then read the next request, or thank "
                    "her and say goodbye; never end the call before she hears it."}


# ---------- "Do not call me again": kept by the server, not only promised by the agent ----------

def stop_calls(body: dict) -> dict:
    """The person on this call asked Silah not to call again (the seller, or whoever answers a wrong number). Any call's
    token works, and her shop need not be open: stopping is always allowed. No call is due or placed after this."""
    from server import calls

    seller = _caller(body.get("call_token"), ("shop", "orders", "morning"), registered=False)
    calls.stop(seller, by="call")
    return {"tool": "stop_calls", "ok": True, "stopped": True,
            "say_this_ar": "تمام، صلة ما بتتصل على هذا الرقم مرة ثانية.",
            "say_this_en": "All right. Silah will not call this number again.",
            "next": "Say say_this_ar (or say_this_en) as it is, say goodbye, then end_call."}


# ---------- m3/AGENT.md section 4: the morning line, read only ----------

def get_seller_morning_line(token: str | None, lang: str | None) -> dict:
    seller = _caller(token, ("morning", "orders"), registered=False)
    lang = _lang(lang)
    if seller != "S-00":  # a caller cannot prove who she is: only the stand-in's line is read (m3/AGENT.md)
        raise ToolError(404, "no morning line for this seller today")
    folder = ROOT / "data" / "morning" / seller
    files = sorted(folder.glob("*.json")) if folder.is_dir() else []
    if not files:
        raise ToolError(404, "no morning line for this seller today")
    line = json.loads(files[-1].read_text(encoding="utf-8"))
    counts = line.get("counts_used") or {}
    taps = counts.get("order_taps")
    return {"tool": "get_seller_morning_line", "ok": True, "seller": seller, "date": line.get("date"),
            "stand_in": True, "order_taps": taps.get("value") if isinstance(taps, dict) else taps,
            "say_this": line.get("text_ar") if lang == "ar" else line.get("text_en"),
            "label": "STAND-IN DATA, NOT A RESULT"}


SAFE_ERROR = re.compile(r"[^\w\s:,.()'-]")


def error_body(tool: str, exc: ToolError) -> dict:
    return {"tool": tool, "ok": False, "error": SAFE_ERROR.sub("", exc.error)[:200], **exc.facts}
