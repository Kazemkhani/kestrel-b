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

from server import brand

ROOT = Path(__file__).resolve().parent.parent
SHOP = ROOT / "web" / "shop"
LANGS = ("ar", "en", "hi", "ur", "ml", "ru", "zh")
def esc(text: str) -> str:
    """Escape text for an element's content (quotes need no escaping there)."""
    return escape(text, quote=False)


SLOT = re.compile(r"\{\{(\w+)\}\}")
BAND_EN = "STAND-IN DATA, NOT A RESULT"

# The mark, the header and the "About this prototype" panel come from server/brand.py, which reads the one
# swappable brand folder (web/shop/brand/). MARK stays here as the header mark for older callers.
MARK = brand.mark()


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


def about_link(lang: str) -> str:
    return f'<a class="bar-link" href="#about">{esc(strings(lang)["about_link"])}</a>'


def shop_about(lang: str, standin: bool, seller: dict | None, extra: list[str] | None = None) -> str:
    """The page's honesty notes, gathered in one calm panel (always in the page, never folded away)."""
    s = strings(lang)
    lines = notes(lang, standin, seller).split("\n") + (extra or []) + [f'<p class="connects">{esc(s["connects"])}</p>']
    return brand.about(s["about_title"], lines, lang, s["dir"])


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
            "styles": brand.styles(s["dir"]),
            "band": band(fixture),
            "header": brand.header(f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}", about_link(lang)),
            "lang_links": lang_links(f"/s/{sticker}", lang),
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
            "ship_link": ship_link(market, lang),
            "still_caption": esc(s["still_caption"]),
            "about": shop_about(lang, standin, seller),
            "footer": footer(lang),
        },
    )


def ship_link(market: dict, lang: str) -> str:
    """A link from "How she delivers" to the shipping test prices (/ship-quote), from her town when it is one of
    the four the page knows. The shipping page is in English and Arabic; Arabic and Urdu readers get Arabic, as
    the header's home link does."""
    from urllib.parse import urlencode

    from shipping.places import SELLER_TOWNS

    query = {"lang": "ar" if lang in ("ar", "ur") else "en"}
    town = str(market.get("town") or "").strip().lower()
    key = next((k for k, (en, ar) in SELLER_TOWNS.items() if town in (k, en.lower(), ar)), None)
    if key:
        query = {"town": key, **query}
    text = esc(strings(lang)["ship_link"])
    return f'<a class="quiet-link ship-link" href="/ship-quote?{escape(urlencode(query))}" data-test="ship-link">{text}</a>'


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
            "styles": brand.styles(s["dir"]),
            "band": band(True),
            "header": brand.header(f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}", about_link(lang)),
            "demo_heading": esc(s["demo_heading"]),
            "demo_heading_en": heading_en,
            "thread_to": esc(s["thread_to"]),
            "message_ar": message_html,
            "demo_gloss": esc(s["demo_gloss"]),
            "gloss_en": esc(gloss_en),
            "code_line": code_line,
            "back_href": f"/s/{sticker}?lang={lang}",
            "back": esc(s["back"]),
            "order_still_caption": esc(s["order_still_caption"]),
            "about": shop_about(lang, True, None, [f'<p class="note">{esc(s["demo_note"])}</p>']),
            "footer": footer(),
        },
    )


def render_notice(key: str, fixture: bool) -> str:
    return fill(
        template("notice.html"),
        {
            "styles": brand.STYLES,
            "band": band(fixture),
            "header": brand.header(),
            "text_en": esc(strings("en")[key]),
            "text_ar": esc(strings("ar")[key]),
            "footer": footer(),
        },
    )
