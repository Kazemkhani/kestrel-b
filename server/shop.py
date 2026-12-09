"""Render the one-page shop, the demo-order page and the plain notice pages.

Templates live in web/shop/ (index.html, demo-order.html, notice.html) with
{{slot}} markers; interface strings in web/shop/i18n/<lang>.json. Every value
from a catalogue is escaped. Unit 1 offers Arabic and English; WP-13 unit 2
adds hi, ur, ml and tl.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOP = ROOT / "web" / "shop"
LANGS = ("en", "ar")
def esc(text: str) -> str:
    """Escape text for an element's content (quotes need no escaping there)."""
    return escape(text, quote=False)


SLOT = re.compile(r"\{\{(\w+)\}\}")
BAND_EN = "STAND-IN DATA, NOT A RESULT"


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


def footer() -> str:
    en, ar = strings("en"), strings("ar")
    return (
        '<footer class="foot">'
        f'<p lang="en" dir="ltr">{esc(en["footer"])}</p>'
        f'<p lang="ar" dir="rtl">{esc(ar["footer"])}</p>'
        "</footer>"
    )


def notes(lang: str, standin: bool) -> str:
    s = strings(lang)
    parts = []
    if s.get("machine_translated") and not s.get("checked_by_role"):
        en_note = strings("en")["mt_note"]
        parts.append(
            f'<p class="mt" data-test="mt-note"><span lang="en" dir="ltr">{esc(en_note)}</span> '
            f"<span>{esc(s['mt_note'])}</span></p>"
        )
    if standin:
        parts.append(f'<p class="standin">{esc(s["standin_note"])}</p>')
    return "\n".join(parts)


def lang_links(path: str, lang: str) -> str:
    links = []
    for code in LANGS:
        name = esc(strings(code)["lang_name"])
        current = ' aria-current="true"' if code == lang else ""
        links.append(f'<a href="{path}?lang={code}" lang="{code}" hreflang="{code}"{current}>{name}</a>')
    return " ".join(links)


def number_text(value: float) -> str:
    return f"{value:g}"


def price_html(price: dict, lang: str) -> str:
    s = strings(lang)
    if price.get("value") is None:
        main = esc(price.get("why_missing", ""))
    else:
        main = f"{number_text(price['value'])} {esc(s['currency'])}"
    lines = [f'<span class="price" data-test="price"><bdi>{main}</bdi></span>']
    if price.get("kind") == "simulated":
        lines.append(
            f'<span class="estimate">{esc(s["estimate"])} '
            f'<span lang="en" dir="ltr">{esc(price.get("assumption", ""))}</span></span>'
        )
    lines.append(
        f'<span class="source">{esc(s["source"])} '
        f'<span lang="en" dir="ltr">{esc(price.get("source", ""))}</span></span>'
    )
    return "\n".join(lines)


def product_html(product: dict, lang: str, checked: bool) -> str:
    s = strings(lang)
    names, units = product.get("names", {}), product.get("unit_label", {})
    name = names.get(lang) or names.get("en") or product["product_id"]
    unit = units.get(lang) or units.get("en") or ""
    if product.get("photo"):
        photo = f'<img class="photo" src="/{escape(product["photo"])}" alt="{escape(name)}">'
    else:
        photo = f'<span class="photo empty" aria-hidden="true">{esc(s["no_photo"])}</span>'
    return (
        '<label class="product">'
        f'<input type="radio" name="p" value="{escape(product["product_id"])}"{" checked" if checked else ""}>'
        f"{photo}"
        '<span class="info">'
        f'<span class="name">{esc(name)}</span>'
        f'<span class="unit">{esc(unit)}</span>'
        f"{price_html(product['price'], lang)}"
        "</span></label>"
    )


def render_shop(seller: dict, sticker: str, lang: str, fixture: bool) -> str:
    s = strings(lang)
    intro = seller.get("intro_ar") if lang == "ar" else seller.get("intro_en") or seller.get("intro_ar")
    words_note = s["words_note"] if lang == "ar" else strings("en")["words_note"]
    delivery = (seller.get("delivery") or {}).get(lang) or (seller.get("delivery") or {}).get("en", "")
    market = seller.get("market", {})
    products = seller.get("products", [])
    return fill(
        template("index.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(f"{s['title']}: {seller.get('stall_name', {}).get(lang, '')}"),
            "band": band(fixture),
            "lang_links": lang_links(f"/s/{sticker}", lang),
            "notes": notes(lang, sticker == "000"),
            "stall_name": esc(seller.get("stall_name", {}).get(lang) or seller.get("stall_name", {}).get("en", "")),
            "market": esc(market.get("name_ar") if lang == "ar" else market.get("name_en", "")),
            "words_heading": esc(s["words_heading"]),
            "words_note": esc(words_note),
            "intro": esc(intro or ""),
            "order_action": f"/o/{sticker}",
            "choose": esc(s["choose"]),
            "products": "\n".join(product_html(p, lang, i == 0) for i, p in enumerate(products)),
            "order_button": esc(s["order_button"]),
            "delivery_heading": esc(s["delivery_heading"]),
            "delivery": esc(s["quote_open"] + delivery + s["quote_close"]),
            "her_words_mark": esc(s["her_words_mark"]),
            "connects": esc(s["connects"]),
            "footer": footer(),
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
            "footer": footer(),
        },
    )


def render_notice(key: str, fixture: bool) -> str:
    return fill(
        template("notice.html"),
        {
            "band": band(fixture),
            "text_en": esc(strings("en")[key]),
            "text_ar": esc(strings("ar")[key]),
            "footer": footer(),
        },
    )
