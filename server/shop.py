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
    """No band on any page (owner's decision, 16 Dec 2026): the one honesty line is the footer."""
    return ""


def footer(lang: str = "en", sample: bool = False) -> str:
    """The one small line at the foot of every page, in the page's language. The sample shop says it is one."""
    s = strings(lang if lang in LANGS else "en")
    return f'<footer class="foot" data-test="foot"><p>{esc(s["footer_sample" if sample else "footer"])}</p></footer>'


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


def price_html(price: dict, lang: str) -> str:
    return price_span(price, lang)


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
        price = product["price"]
        said = s["price_not_stated"] if price.get("value") is None else f"{number_text(price['value'])} {s['currency_spoken']}"
        lines.append(f"{product_name(product, lang)}{comma + unit if unit else ''}: {said}.")
    delivery = pick(seller.get("delivery"), lang)
    if delivery:
        lines.append(f"{s['delivery_heading']}: {delivery}")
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
        '<span class="listen-icon" aria-hidden="true"><svg viewBox="0 0 20 20" focusable="false">'
        '<path class="i-play" d="M6 4.2v11.6L15.5 10z"/><path class="i-pause" d="M5.5 4h3v12h-3zM11.5 4h3v12h-3z"/></svg></span>'
        f"<span>{esc(s['listen_button'])}</span></button>"
        f'<audio preload="none" src="{escape(src)}" data-test="listen-audio"></audio>'
        "</section>"
    )


def voice_html(seller: dict, lang: str, standin: bool) -> str:
    if not (seller.get("voice_playable") is True and seller.get("voice_note")):
        return ""  # she did not agree that visitors may hear her voice: her words show as text only
    s = strings(lang)
    return (
        '<section class="voice" data-test="voice">'
        f"<h2>{esc(s['voice_heading'])}</h2>"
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
        "</div>"
    )


# The sample shop's own picture: Umm Hamad at her stall, a still from the team's clay film (she is its seller),
# cropped square from the full-resolution frame so her whole head and the box show, sharp at twice the size.
STALL_PIC = (
    '<figure class="stall-pic"><img src="/shop/art/umm-hamad-shop-800.webp" srcset="/shop/art/umm-hamad-shop-480.webp 480w, '
    '/shop/art/umm-hamad-shop-800.webp 800w, /shop/art/umm-hamad-shop-1200.webp 1200w" '
    'sizes="(min-width: 900px) 400px, (min-width: 600px) 360px, 72vw" width="1200" height="1200" '
    'alt="" decoding="async" fetchpriority="high"></figure>'
)


def render_shop(seller: dict, sticker: str, lang: str, fixture: bool) -> str:
    s = strings(lang)
    standin = sticker == "000"
    about = pick(seller.get("description") or seller.get("intro"), lang)
    if not about:  # an entry from before voice to shop
        about = seller.get("intro_ar") if lang == "ar" else seller.get("intro_en") or seller.get("intro_ar") or ""
    market = seller.get("market", {})
    products = seller.get("products", [])
    return fill(
        template("index.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(pick(seller.get("stall_name"), lang)),
            "styles": brand.styles(s["dir"]),
            "band": "",
            "header": brand.header(f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}"),
            "lang_links": lang_links(f"/s/{sticker}", lang),
            "stall_pic": STALL_PIC if standin else "",
            "stall_name": esc(pick(seller.get("stall_name"), lang)),
            "listen": listen_html(seller, lang) if standin else "",
            "words_heading": esc(s["words_heading"]),
            "intro": esc(about),
            "voice": voice_html(seller, lang, standin),
            "order_action": f"/o/{sticker}",
            "choose": esc(s["choose"]),
            "products": "\n".join(product_html(p, lang, i == 0) for i, p in enumerate(products)),
            "order_button": esc(order_button(seller, lang)),
            "delivery_heading": esc(s["delivery_heading"]),
            "delivery": esc(pick(seller.get("delivery"), lang)),
            "ship_link": ship_link(market, lang),
            "footer": footer(lang, sample=standin),
        },
    )


def order_button(seller: dict, lang: str) -> str:
    """"Order on WhatsApp", or "Order" when she chose "call me through Silah" (plan/PHONE-FIRST-SELLER.md WP-P2)."""
    if seller.get("order_via") == "silah_call":
        phone = json.loads((SHOP / "i18n" / "phone.json").read_text(encoding="utf-8"))
        return (phone.get(lang) or phone["en"])["order_button_call"]
    return strings(lang)["order_button"]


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


def render_demo_order(sticker: str, lang: str, message_ar: str, gloss_en: str, order_code: str | None,
                      shop_name: str = "") -> str:
    """The sample shop's tap: the order as WhatsApp opens it, ready to send (sticker 000 never opens WhatsApp)."""
    s = strings(lang)
    if order_code:
        message_html = esc(message_ar).replace(esc(order_code), f'<bdi class="nowrap">{esc(order_code)}</bdi>', 1)
        code_line = f'{esc(s["demo_code"])} <bdi class="code">{esc(order_code)}</bdi>'
    else:
        message_html = esc(message_ar)
        code_line = ""
    gloss = "" if lang == "ar" else (
        f'<p class="gloss" lang="en" dir="ltr"><span class="small">{esc(strings("en")["demo_gloss"])}</span> {esc(gloss_en)}</p>'
    )
    return fill(
        template("demo-order.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(s["demo_heading"]),
            "styles": brand.styles(s["dir"]),
            "band": "",
            "header": brand.header(f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}"),
            "demo_heading": esc(s["demo_heading"]),
            "demo_sub": esc(s["demo_sub"]),
            "shop_name": esc(shop_name),
            "message_ar": message_html,
            "gloss": gloss,
            "code_line": code_line,
            "demo_next": esc(s["demo_next"]),
            "back_href": f"/s/{sticker}?lang={lang}",
            "back": esc(s["back"]),
            "footer": footer(lang, sample=True),
        },
    )


def render_notice(key: str, fixture: bool) -> str:
    return fill(
        template("notice.html"),
        {
            "styles": brand.STYLES,
            "band": "",
            "header": brand.header(),
            "text_en": esc(strings("en")[key]),
            "text_ar": esc(strings("ar")[key]),
            "footer": footer(),
        },
    )
