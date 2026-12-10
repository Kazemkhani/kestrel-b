"""Render the one-page shop, the demo-order page and the plain notice pages.

Templates live in web/shop/ (index.html, demo-order.html, notice.html) with
{{slot}} markers; interface strings in web/shop/i18n/<lang>.json. Every value
from a catalogue is escaped. Seven visitor languages (ar, en, hi, ur, ml, ru,
zh); ar and ur are right to left (their i18n file says dir rtl). Every string
and translation not checked by a native speaker carries the machine-translation
note. The "listen" audio is pre-generated and committed next to the stand-in
(web/shop/standin/<code>/listen.json); the page never calls a provider.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOP = ROOT / "web" / "shop"
LANGS = ("ar", "en", "hi", "ur", "ml", "ru", "zh")
def esc(text: str) -> str:
    """Escape text for an element's content (quotes need no escaping there)."""
    return escape(text, quote=False)


SLOT = re.compile(r"\{\{(\w+)\}\}")
BAND_EN = "STAND-IN DATA, NOT A RESULT"

# The Silah mark: two clay dates leaning together, tied at their tips by one
# thread with a small knot, beside صِلة and SILAH. Drawn from the sticker's code
# (field-kit STICKER/sticker_v2.py, mark()); flat fills, no gradient.
_DATE = (
    '<ellipse rx="1.85" ry="2.85" fill="#CA824B"/>'
    '<path d="M-1.85 0.2 A1.85 2.85 0 0 0 1.85 0.2 A1.85 1.4 0 0 1 -1.85 0.2Z" fill="#9C5E2E" opacity="0.28"/>'
    '<ellipse cx="-0.6" cy="-1.2" rx="0.5" ry="0.95" fill="#E2AD7C"/>'
)
MARK = (
    '<div class="mark" role="img" aria-label="Silah صِلة" data-test="mark">'
    '<svg class="mark-dates" viewBox="0.5 -0.5 10 7.9" aria-hidden="true" focusable="false">'
    f'<g transform="translate(3 4.2) rotate(24)">{_DATE}</g>'
    f'<g transform="translate(8 4.2) rotate(-24)">{_DATE}</g>'
    '<path d="M4.16 1.6 Q 5.5 -0.6 6.84 1.6" fill="none" stroke="#9C5E2E" stroke-width="0.42" stroke-linecap="round"/>'
    '<circle cx="5.5" cy="0.5" r="0.55" fill="#9C5E2E"/>'
    "</svg>"
    '<span class="mark-words" aria-hidden="true"><span class="mark-ar" lang="ar" dir="rtl">صِلة</span>'
    '<span class="mark-en" lang="en" dir="ltr">SILAH</span></span>'
    "</div>"
)


@lru_cache(maxsize=None)
def strings(lang: str) -> dict:
    return json.loads((SHOP / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))


def pick_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "en"


def fill(template: str, values: dict[str, str]) -> str:
    """Replace every {{slot}}; a slot without a value is an error, never left blank."""

    def sub(match: re.Match) -> str:
        key = match.group(1)
        if key not in values:
            raise KeyError(f"template slot {key} has no value")
        return values[key]

    return SLOT.sub(sub, template)


def template(name: str) -> str:
    return (SHOP / name).read_text(encoding="utf-8")


def band(show: bool) -> str:
    if not show:
        return ""
    ar = strings("ar")["band"]
    return (
        f'<p class="band" data-test="band" role="status">{BAND_EN} '
        f'<span lang="ar" dir="rtl">{esc(ar)}</span></p>'
    )


def footer(lang: str = "en") -> str:
    en, ar = strings("en"), strings("ar")
    extra = ""
    if lang not in ("en", "ar"):
        s = strings(lang)
        extra = f'<p lang="{lang}" dir="{s["dir"]}">{esc(s["footer"])}</p>'
    return (
        '<footer class="foot">'
        f'<p lang="en" dir="ltr">{esc(en["footer"])}</p>'
        f'<p lang="ar" dir="rtl">{esc(ar["footer"])}</p>'
        f"{extra}"
        "</footer>"
    )


def notes(lang: str, standin: bool, seller: dict | None = None) -> str:
    s = strings(lang)
    parts = []
    translated = lang in ((seller or {}).get("machine_translated_languages") or [])
    if (s.get("machine_translated") and not s.get("checked_by_role")) or translated:
        en_note = strings("en")["mt_note"]
        own = "" if lang == "en" else f" <span>{esc(s['mt_note'])}</span>"  # English says it once
        parts.append(f'<p class="mt" data-test="mt-note"><span lang="en" dir="ltr">{esc(en_note)}</span>{own}</p>')
    if standin:
        parts.append(f'<p class="standin">{esc(s["standin_note"])}</p>')
    return "\n".join(parts)


def lang_links(path: str, lang: str) -> str:
    links = []
    for code in LANGS:
        name = esc(strings(code)["lang_name"])
        current = ' aria-current="page"' if code == lang else ""
        links.append(f'<a href="{path}?lang={code}" lang="{code}" hreflang="{code}"{current}>{name}</a>')
    return " ".join(links)


def number_text(value: float) -> str:
    return f"{value:g}"


def price_text(price: dict, lang: str) -> str:
    s = strings(lang)
    if price.get("value") is None:
        return s["price_not_stated"]
    return f"{number_text(price['value'])} {s['currency']}"


def price_span(price: dict, lang: str) -> str:
    none = price.get("value") is None
    return f'<span class="price{" none" if none else ""}" data-test="price"><bdi>{esc(price_text(price, lang))}</bdi></span>'


def price_why(price: dict, lang: str) -> str:
    """The price's estimate line and source, folded behind one small disclosure (always in the page)."""
    s = strings(lang)
    none = price.get("value") is None
    why = []
    if price.get("kind") == "simulated" and not none:  # no value, nothing estimated
        why.append(
            f'<span class="estimate">{esc(s["estimate"])} '
            f'<span lang="en" dir="ltr">{esc(price.get("assumption", ""))}</span></span>'
        )
    why.append(
        f'<span class="source">{esc(s["source"])} '
        f'<span lang="en" dir="ltr">{esc(price.get("source", ""))}</span></span>'
    )
    return (
        f'<details class="why" data-test="price-why"><summary>{esc(s["price_why"])}</summary>'
        + "".join(why)
        + "</details>"
    )


def price_html(price: dict, lang: str) -> str:
    return f"{price_span(price, lang)}\n{price_why(price, lang)}"


def pick(texts: dict | None, lang: str) -> str:
    """The text in the visitor's language, else English, else Arabic, else nothing."""
    texts = texts or {}
    return texts.get(lang) or texts.get("en") or texts.get("ar") or ""


def product_name(product: dict, lang: str) -> str:
    return pick(product.get("names"), lang) or product["product_id"]


def product_unit(product: dict, lang: str) -> str:
    return pick(product.get("unit_label"), lang)


def listen_text(seller: dict, lang: str) -> str:
    """The page's words, read aloud by the "listen" audio. A change here makes the
    committed audio stale, and the page then hides the button (tests catch it)."""
    s = strings(lang)
    lines = [s["listen_intro"], pick(seller.get("stall_name"), lang) + "."]
    about = pick(seller.get("description") or seller.get("intro"), lang)
    if about:
        lines.append(about)
    comma = {"ar": "، ", "ur": "، ", "zh": "，"}.get(lang, ", ")
    for product in seller.get("products", []):
        unit = product_unit(product, lang)
        lines.append(f"{product_name(product, lang)}{comma + unit if unit else ''}: {price_text(product['price'], lang)}.")
    delivery = pick(seller.get("delivery"), lang)
    if delivery:
        lines.append(f"{s['delivery_heading']}: {delivery}")
    lines.append(s["connects"])
    return "\n".join(lines)


def listen_manifest(seller: dict) -> tuple[str, dict]:
    """(site folder, manifest) of the pre-generated listen audio for a stand-in seller, or ("", {})."""
    folder = f"shop/standin/{seller.get('seller_code', '')}"
    path = SHOP.parent / folder / "listen.json"
    if not path.is_file():
        return "", {}
    return folder, json.loads(path.read_text(encoding="utf-8"))


def listen_html(seller: dict, lang: str) -> str:
    folder, manifest = listen_manifest(seller)
    entry = manifest.get("languages", {}).get(lang)
    if not entry or entry.get("text_sha256") != hashlib.sha256(listen_text(seller, lang).encode("utf-8")).hexdigest():
        return ""  # no audio, or audio of older words: never play something the page no longer says
    s = strings(lang)
    src = f"/{folder}/{entry['file']}"
    return (
        '<section class="listen" data-test="listen">'
        f'<button type="button" class="listen-button" data-test="listen-button" aria-pressed="false" data-src="{escape(src)}">'
        f"{esc(s['listen_button'])}</button>"
        f'<audio preload="none" src="{escape(src)}" data-test="listen-audio"></audio>'
        f'<span class="small">{esc(s["listen_label"])}</span>'
        "</section>"
    )


def voice_html(seller: dict, lang: str, standin: bool) -> str:
    if not (seller.get("voice_playable") is True and seller.get("voice_note")):
        return ""  # she did not agree that visitors may hear her voice: her words show as text only
    s = strings(lang)
    label = s["voice_label_standin"] if standin else s["voice_label_seller"]
    return (
        '<section class="voice" data-test="voice">'
        f"<h2>{esc(s['voice_heading'])}</h2>"
        f'<p class="small">{esc(label)}</p>'
        f'<audio controls preload="none" src="/{escape(seller["voice_note"])}" data-test="voice-audio" lang="ar"></audio>'
        "</section>"
    )


def product_html(product: dict, lang: str, checked: bool) -> str:
    s = strings(lang)
    name, unit = product_name(product, lang), product_unit(product, lang)
    if product.get("photo"):
        photo = (f'<img class="photo" src="/{escape(product["photo"])}" alt="{escape(name)}" '
                 'width="84" height="84" decoding="async">')
    else:
        photo = f'<span class="photo empty" aria-hidden="true">{esc(s["no_photo"])}</span>'
    # The disclosure sits outside the label, so opening it never picks the product.
    return (
        '<div class="product">'
        '<label class="pick">'
        f'<input type="radio" name="p" value="{escape(product["product_id"])}"{" checked" if checked else ""}>'
        f"{photo}"
        '<span class="info">'
        f'<span class="name">{esc(name)}</span>'
        f'<span class="unit">{esc(unit)}</span>'
        f"{price_span(product['price'], lang)}"
        "</span></label>"
        f"{price_why(product['price'], lang)}"
        "</div>"
    )


def render_shop(seller: dict, sticker: str, lang: str, fixture: bool) -> str:
    s = strings(lang)
    standin = sticker == "000"
    about = pick(seller.get("description") or seller.get("intro"), lang)
    if not about:  # an entry from before voice to shop
        about = seller.get("intro_ar") if lang == "ar" else seller.get("intro_en") or seller.get("intro_ar") or ""
    words_note = s["about_note_standin"] if standin else s["words_note"]
    market = seller.get("market", {})
    products = seller.get("products", [])
    return fill(
        template("index.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(f"{s['title']}: {pick(seller.get('stall_name'), lang)}"),
            "band": band(fixture),
            "mark": MARK,
            "lang_links": lang_links(f"/s/{sticker}", lang),
            "notes": notes(lang, standin, seller),
            "stall_name": esc(pick(seller.get("stall_name"), lang)),
            "market": esc(market.get("name_ar") if lang in ("ar", "ur") else market.get("name_en", "")),
            "listen": listen_html(seller, lang) if standin else "",
            "words_heading": esc(s["words_heading"]),
            "words_note": esc(words_note),
            "intro": esc(about),
            "voice": voice_html(seller, lang, standin),
            "order_action": f"/o/{sticker}",
            "choose": esc(s["choose"]),
            "products": "\n".join(product_html(p, lang, i == 0) for i, p in enumerate(products)),
            "order_button": esc(s["order_button"]),
            "delivery_heading": esc(s["delivery_heading"]),
            "delivery": esc(s["quote_open"] + pick(seller.get("delivery"), lang) + s["quote_close"]),
            "her_words_mark": esc(s["her_words_mark"]),
            "connects": esc(s["connects"]),
            "still_caption": esc(s["still_caption"]),
            "footer": footer(lang),
        },
    )


def render_demo_order(sticker: str, lang: str, message_ar: str, gloss_en: str, order_code: str | None) -> str:
    s = strings(lang)
    if order_code:
        message_html = esc(message_ar).replace(esc(order_code), f'<bdi class="nowrap">{esc(order_code)}</bdi>', 1)
        code_line = f'{esc(s["demo_code"])} <bdi class="code">{esc(order_code)}</bdi>'
    else:
        message_html = esc(message_ar)
        code_line = esc(s["no_code"])
    heading_en = (
        ""
        if lang == "en"
        else f'<p class="demo-heading-en" lang="en" dir="ltr">{esc(strings("en")["demo_heading"])}</p>'
    )
    return fill(
        template("demo-order.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(s["title"]),
            "band": band(True),
            "mark": MARK,
            "notes": notes(lang, True),
            "demo_heading": esc(s["demo_heading"]),
            "demo_heading_en": heading_en,
            "message_ar": message_html,
            "demo_gloss": esc(s["demo_gloss"]),
            "gloss_en": esc(gloss_en),
            "code_line": code_line,
            "demo_note": esc(s["demo_note"]),
            "back_href": f"/s/{sticker}?lang={lang}",
            "back": esc(s["back"]),
            "order_still_caption": esc(s["order_still_caption"]),
            "footer": footer(),
        },
    )


def render_home(fixture: bool) -> str:
    """The small home page at /: what Silah is, for visitors and for sellers, in English and Arabic."""
    return fill(template("home.html"), {"band": band(fixture), "mark": MARK, "footer": footer()})


def render_notice(key: str, fixture: bool) -> str:
    return fill(
        template("notice.html"),
        {
            "band": band(fixture),
            "mark": MARK,
            "text_en": esc(strings("en")[key]),
            "text_ar": esc(strings("ar")[key]),
            "footer": footer(),
        },
    )
