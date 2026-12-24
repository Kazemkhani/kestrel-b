"""The hall screen: /stage, one phone call on a wall, and its feed, /api/stage.

/stage alone is the rehearsal: the sample seller (S-00), her sample voice note and her sample prices, always labelled.
/stage#<token> is live: one seller's call, as it happens, for one screen.

  python -m server.stage open --seller S-91 --name-ar "أم سعيد" --name-en "Umm Saeed" --she-agreed
  python -m server.stage close --seller S-91

`open` is the only way in. It needs --she-agreed (her words will be on a wall), writes stage/<seller>.json to the
private store, and prints one address, /stage#<token>. The token is call_token's own (purpose "stage", 3 hours): it
reads this feed and nothing else, and no other token reads the feed. It holds a random id made for this one opening;
the file keeps only the id's hash, so `close`, or another `open`, ends every earlier key. It sits after the #, so a browser never sends
it in an address; the page sends it in the X-Silah-Stage header. Never log that header.

With no open stage every hook here does nothing. `close` runs in another process, so an event is stored only over the
version of the file that was read, and only in the opening it happened in: her words never come back after a close. A
hook never raises. `heard` is not waited for at all and the others for HOOK_SECONDS at most: the screen must never cost
her the call.

GET /api/stage?after=<seq> answers {"now", "name", "name_ar", "events": [{"seq", "type", "at", ...}], "qr"?}. The names
are the ones she agreed to; they come with every answer, because a call that was not placed by server/calls.py leaves no
call_placed. Types, in order:
  call_placed   calls/<seller>.json holds a call made since the stage was opened (time only, from calls.note_call)
  heard         create_draft_shop was asked for: for each product, its name, its price words and one short phrase cut
                from her words (server/wall.py). The rest of what she said never enters this file or the feed
  draft         it answered: names in the languages it has, and the prices that code read from her words
  ask_again     it could not make a shop from what it heard (422)
  published     publish_shop answered: she said yes to the read-back she heard; her sticker pages, and the languages
                her page really has (never more than that)
Whether she has picked up is not known here (the ElevenLabs key never goes to the cloud): the presenter presses A.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from onboard import numbers
from server import call_token, catalogue, private_store, registry, shop, wall

UAE = timezone(timedelta(hours=4))
HEADER = "x-silah-stage"
HOURS = 3
PER_CALL = 100  # seq = 100 for each call since opening + the place inside it, so a second try starts the screen again
HOOK_SECONDS = 0.3  # the longest a slow store may hold her call for the screen's sake, for each event after `heard`
_lock = threading.Lock()
_keeper = ThreadPoolExecutor(max_workers=1, thread_name_prefix="silah-stage")  # one at a time, so events keep their order


def _now() -> datetime:
    return datetime.now(UAE)


def _name(seller: str) -> str:
    return f"stage/{seller}.json"


# ---------- the feed ----------

def _hash(opening: str) -> str:
    return hashlib.sha256(opening.encode()).hexdigest()


def _is_open(rec: dict | None) -> bool:
    return bool(rec) and datetime.fromisoformat(rec["expires_at"]) > _now()


def _open(seller: str) -> dict | None:
    rec = private_store.get(_name(seller))
    return rec if _is_open(rec) else None


def _calls_since(seller: str, opened_at: str) -> list[str]:
    log = private_store.get(f"calls/{seller}.json") or {"calls": []}
    return [c for c in log["calls"] if datetime.fromisoformat(c) >= datetime.fromisoformat(opened_at)]


def _keep(seller: str, kind: str, at: str, facts) -> None:
    try:
        with _lock:
            seen = _open(seller)
            if seen is None or at < seen["opened_exactly"]:  # it happened before this opening: it belongs to none
                return
            call, said = max(1, len(_calls_since(seller, seen["opened_at"]))), facts()

            def add(rec: dict | None) -> dict | None:
                """The file as it is stored now, with this event. Closed, or opened again, since it was read: nothing."""
                if not _is_open(rec) or rec["opening"] != seen["opening"]:
                    return None
                mine = [e for e in rec["events"] if e["seq"] // PER_CALL == call]
                if len(mine) + 2 >= PER_CALL:  # 1 is call_placed
                    return None
                if kind == "published" and mine and mine[-1]["type"] == kind:  # the same publish sent again
                    return None
                rec["events"].append({"seq": call * PER_CALL + len(mine) + 2, "type": kind, "at": at, **said})
                return rec

            private_store.update(_name(seller), add)
    except Exception as exc:  # noqa: BLE001 - her call goes on whatever happens to the screen
        print(f"stage event not kept: {type(exc).__name__}", file=sys.stderr)


def _hook(seller: str, kind: str, facts, wait: bool = True) -> None:
    """Add one event if her stage is open. `facts` is called only then. Never raises, never waits long, and says
    nothing about a value."""
    try:
        kept = _keeper.submit(_keep, seller, kind, _now().isoformat(), facts)
        if wait:
            kept.result(timeout=HOOK_SECONDS)
    except Exception as exc:  # noqa: BLE001 - a slow store: the event is kept late or not at all
        print(f"stage event not waited for: {type(exc).__name__}", file=sys.stderr)


def note(seller: str, kind: str, **facts) -> None:
    _hook(seller, kind, lambda: facts)


def heard(seller: str, words_ar: str, products: list[dict]) -> None:
    """What she said about each product the agent pointed at, if its name stands in her words (the test her draft makes,
    onboard/pipeline.py). Not waited for: her words are still on their way to the translator."""
    def facts() -> dict:
        from onboard import pipeline

        words, out = pipeline._mask_phones(words_ar.strip()[:4000])[0], []
        for p in products:
            if not numbers.in_transcript(p.get("name_quote"), words):
                continue
            value, _ = numbers.price_in_transcript(p.get("price_quote"), words)
            p = p if value is not None else dict(p, price_quote=None)
            out.append({"name_quote": wall.name(p["name_quote"]), "price_quote": wall.price(p.get("price_quote")),
                        "said": wall.phrase(words, p)})
        return {"products": out}

    _hook(seller, "heard", facts, wait=False)


def _texts(texts: dict | None, cut) -> dict:
    """A name or a unit in each language, its Arabic cut to what a tag holds (`cut`: wall.name or wall.unit). If words
    were cut or a number hidden, the translations still hold them, so only the cut Arabic is sent."""
    ar = " ".join(((texts or {}).get("ar") or "").split())
    shown = cut(ar) or ""
    if wall.GAP in shown or (wall.HIDDEN in shown and wall.HIDDEN not in ar):
        return {"ar": shown}
    rest = {lang: wall.hide(text) for lang, text in (texts or {}).items()
            if lang != "ar" and len(text or "") <= wall.TRANSLATED_CHARS}
    return {**({"ar": shown} if ar else {}), **rest}


def _price(price: dict) -> dict:
    """`unread`: she said something about the price that code could not read, or that is too long to be a price, so the
    wall must not say that she said none."""
    long = price["value"] is not None and len(str(int(price["value"]))) > wall.MAX_PRICE_DIGITS
    return {"price": {"value": None if long else price["value"]},
            "unread": long or "could not be read" in (price.get("why_missing") or "")}


def draft(seller: str, made: dict) -> None:
    """The checked draft. Each product carries its quotes, so the screen ties a price to her words by name."""
    _hook(seller, "draft", lambda: {"products": [
        {"name_quote": wall.name(p["quotes"]["name"]), "price_quote": wall.price(p["quotes"]["price"]),
         "names": _texts(p["names"], wall.name), "unit_label": _texts(p.get("unit_label"), wall.unit), **_price(p["price"])}
        for p in made["products"]]})


def snapshot(token: str | None, after: int) -> dict | None:
    """What the screen has not seen yet; None when the token or the stage is not valid (the route answers 404)."""
    try:
        seller, opening = call_token.read(token, ("stage",))
    except call_token.BadToken:
        return None
    rec = _open(seller)
    if rec is None or not hmac.compare_digest(_hash(opening), rec["opening"]) or registry.status_for(seller) != "open":
        return None
    calls = _calls_since(seller, rec["opened_at"])
    events = list(rec["events"])
    if calls:
        events.append({"seq": len(calls) * PER_CALL + 1, "type": "call_placed", "at": calls[-1],
                       "name": rec["name_en"], "name_ar": rec["name_ar"], "no_face": True})
    latest = max([e["seq"] // PER_CALL for e in events], default=0)
    events = sorted((e for e in events if e["seq"] // PER_CALL == latest and e["seq"] > after), key=lambda e: e["seq"])
    out = {"now": _now().isoformat(), "name": rec["name_en"], "name_ar": rec["name_ar"], "events": events}
    pages = next((e["shop_pages"] for e in events if e["type"] == "published"), [])
    if pages:
        out["qr"] = sticker_svg(pages[0])
    return out


# ---------- the page ----------

@lru_cache(maxsize=None)
def sticker_svg(page: str) -> str:
    """Her sticker, drawn (never a picture enlarged), so its code is sharp on a wall."""
    import qrcode

    qr = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(os.environ.get("SILAH_PUBLIC_URL", "https://silah.amirkazemkhani.com").rstrip("/") + page)
    qr.make(fit=True)
    grid = qr.get_matrix()
    path = "".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(grid) for x, on in enumerate(row) if on)
    mark = (shop.SHOP / "brand" / "mark.svg").read_text(encoding="utf-8")
    dates = mark[mark.index("</title>") + 8: mark.index('<g class="m-words"')].replace("#9C5E2E", "#E2AD7C")
    words = mark[mark.index('<g class="m-words"'): mark.rindex("</svg>")].replace("#9C5E2E", "#F7F3EC")
    return ('<svg class="felt" viewBox="0 0 200 200" role="img" aria-label="Her sticker">'
            '<circle cx="100" cy="100" r="99" fill="#486E4E"/><circle cx="100" cy="100" r="93" fill="none" stroke="#E2AD7C" stroke-width="1.6" stroke-dasharray="5 4"/>'
            f'<g transform="translate(100 27) scale(3)"><g transform="translate(8.1 0)">{dates}</g></g>'
            '<rect x="37" y="42" width="126" height="126" rx="7" fill="#F7F3EC"/>'
            f'<g transform="translate(47.8 52.8) scale({104.4 / len(grid):.4f})"><path fill="#193F38" shape-rendering="crispEdges" d="{path}"/></g>'
            f'<g transform="translate(100 179.5) scale(1.9)"><g transform="translate(-2.9 1.4)">{words}</g></g></svg>')


def page_data() -> dict:
    """What the page needs before anything happens. The rehearsal is the sample shop itself, so it cannot drift from it."""
    seller = catalogue.standin_seller()
    words = {lang: shop.strings(lang) for lang in shop.LANGS}
    voice = json.loads((shop.SHOP / "standin" / "S-00" / "voice.json").read_text(encoding="utf-8"))
    return {
        "prods": [{"name_quote": p["quotes"]["name"], "price_quote": p["quotes"]["price"], "names": p["names"],
                   "said": wall.phrase(seller["transcript_ar"], {f"{k}_quote": v for k, v in p["quotes"].items()}),
                   "unit_label": p.get("unit_label") or {}, "price": {"value": p["price"]["value"]}}
                  for p in seller["products"]],
        "langs": [[lang, words[lang]["lang_name"]] for lang in shop.LANGS],
        "curs": {lang: words[lang]["currency"] for lang in shop.LANGS},
        "asks": {lang: words[lang]["price_not_stated"] for lang in shop.LANGS},
        "peaks": voice["loudness"],  # her sample voice note, 24 a second
        "caps": [[start, voice["said"]["en"][i]] for i, (start, _end, _product) in enumerate(voice["phrases"])],  # what the sample voice says, in English
        "note": ["Rehearsal. Sample seller, machine voice.", "تجربة. بائعة نموذجية، صوت آلي."],
        "livenote": ["Live call. She agreed to this screen.", "مكالمة مباشرة. وافقت على عرضها."],
        "waitnote": ["Connected. Waiting for her call.", "الاتصال جاهز. ننتظر مكالمتها."],  # the key works; no call yet
        "start": "Play the rehearsal",
        "sticker": sticker_svg("/s/000"),
    }


def render_page() -> str:
    data = json.dumps(page_data(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return shop.fill(shop.template("stage.html"), {"data": data})


# ---------- opening and closing ----------

def open_stage(seller: str, name_ar: str, name_en: str) -> str:
    if registry.status_for(seller) != "open":
        raise ValueError("this seller is not open in the registry")
    for name in (name_ar, name_en):
        if not name or len(name) > 30 or re.search(r"\d", name) or wall.hide(name) != " ".join(name.split()):
            raise ValueError("a short name she agreed to, with no digits")
    opening = secrets.token_hex(16)
    token = call_token.mint(seller, "stage", ttl=HOURS * 3600, opening=opening)  # first: no key, no open stage
    now = _now()
    private_store.put(_name(seller), {"seller_code": seller, "name_ar": name_ar, "name_en": name_en, "events": [],
                                      "opening": _hash(opening),
                                      "opened_at": now.replace(microsecond=0).isoformat(),
                                      "opened_exactly": now.isoformat(),
                                      "expires_at": (now + timedelta(hours=HOURS)).isoformat()})
    return token


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Open or close the hall screen for one seller's call")
    ap.add_argument("do", choices=("open", "close"))
    ap.add_argument("--seller", required=True)
    ap.add_argument("--name-ar", default="البائعة")
    ap.add_argument("--name-en", default="The seller")
    ap.add_argument("--she-agreed", action="store_true", help="she agreed that her words are shown to the hall")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"S-\d\d", a.seller):
        print("STAGE FAIL: --seller must look like S-01")
        return 1
    if a.do == "close":
        private_store.delete(_name(a.seller))
        print("STAGE CLOSED: her words are deleted from the screen's store; the bucket keeps a deleted file seven more days")
        return 0
    if not a.she_agreed:
        print("STAGE NOT OPENED: ask her first, then add --she-agreed")
        return 1
    try:
        token = open_stage(a.seller, a.name_ar, a.name_en)
    except (ValueError, call_token.BadToken) as exc:
        print(f"STAGE NOT OPENED: {exc}")
        return 1
    print(f"STAGE OK /stage#{token}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
