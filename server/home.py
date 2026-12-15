"""The story pages: the home page at / and the sellers page at /sellers, in English and Arabic.

Words live in web/shop/i18n/home.json (Arabic machine translated, labelled on the page). Everything the
story shows of the product is the product's own output, made here at render time: the stand-in seller's
shop in all seven languages (data/sellers/S-00.json through server/catalogue.py), the Arabic order message
(server/order.py, with an example code), and the four carriers' example test prices (shipping/examples.py,
the same parsing a live answer goes through). So the story can never drift from what the product does.
"""

from __future__ import annotations

import json
from functools import lru_cache
from html import escape

from server import brand, catalogue, film, order, shop, twin

HOME_LANGS = ("en", "ar")
EXAMPLE_CODE = "S00-7KQ4PM"  # an example in the real code shape; never stored
SHIP_EXAMPLE = ("liwa", "dubai", "2")

# The brand's date, drawn as on the mark (flat clay: fill, shade, highlight).
DATE_SVG = (
    '<svg class="date-dot" viewBox="-2.4 -3.3 4.8 6.6" aria-hidden="true" focusable="false">'
    '<ellipse rx="1.85" ry="2.85" fill="#CA824B"/>'
    '<path d="M-1.85 0.2A1.85 2.85 0 0 0 1.85 0.2A1.85 1.4 0 0 1-1.85 0.2Z" fill="#9C5E2E" opacity=".28"/>'
    '<ellipse cx="-.6" cy="-1.2" rx=".5" ry=".95" fill="#E2AD7C"/></svg>'
)
# A voice note's waveform: 24 bars, a fixed pattern (drawn, not measured).
_BARS = (5, 9, 14, 8, 18, 22, 12, 16, 24, 19, 10, 15, 21, 26, 17, 11, 20, 14, 8, 13, 18, 9, 6, 4)
WAVE = "".join(
    f'<rect x="{i * 5}" y="{14 - h / 2:g}" width="3" height="{h}" rx="1.5"/>' for i, h in enumerate(_BARS)
)
SELLER_ICONS = (
    # one voice note
    '<svg viewBox="0 0 44 44" aria-hidden="true" focusable="false"><rect x="2" y="6" width="40" height="30" rx="12" '
    'fill="#F0E3D2"/><path d="M10 36l-2 6 8-6z" fill="#F0E3D2"/><g fill="#486E4E"><rect x="11" y="18" width="3" '
    'height="6" rx="1.5"/><rect x="17" y="14" width="3" height="14" rx="1.5"/><rect x="23" y="11" width="3" '
    'height="20" rx="1.5"/><rect x="29" y="15" width="3" height="12" rx="1.5"/></g></svg>',
    # the sticker on a box: the green felt disc, its paper code window tied round by the thread
    '<svg viewBox="0 0 44 44" aria-hidden="true" focusable="false"><rect x="3" y="14" width="38" height="25" rx="3" '
    'fill="#F0E3D2"/><circle cx="22" cy="21" r="13" fill="#486E4E"/><rect x="17" y="18" width="10" height="10" rx="1.6" '
    'fill="#F7F3EC"/><path d="M16 17.4h12v11.8H16z" fill="none" stroke="#E2AD7C" stroke-width="1" stroke-linejoin="round"/>'
    '<ellipse cx="20" cy="13.6" rx="1.5" ry="2.2" fill="#CA824B" transform="rotate(20 20 13.6)"/><ellipse cx="24" '
    'cy="13.6" rx="1.5" ry="2.2" fill="#CA824B" transform="rotate(-20 24 13.6)"/></svg>',
    # the morning line
    '<svg viewBox="0 0 44 44" aria-hidden="true" focusable="false"><path d="M8 30a14 14 0 0 1 28 0z" fill="#E2AD7C"/>'
    '<path d="M4 31h36" stroke="#193F38" stroke-width="2" stroke-linecap="round"/><g stroke="#CA824B" '
    'stroke-width="2" stroke-linecap="round"><path d="M22 8v5M9 14l3.5 3.5M35 14l-3.5 3.5"/></g></svg>',
)


@lru_cache(maxsize=None)
def words() -> dict:
    return json.loads((shop.SHOP / "i18n" / "home.json").read_text(encoding="utf-8"))


def pick_home_lang(lang: str | None) -> str:
    return lang if lang in HOME_LANGS else "en"


def esc(text: str) -> str:
    return escape(text, quote=False)


def attr(text: str) -> str:
    return escape(text, quote=True)


def header(lang: str, w: dict) -> str:
    other = w["other_lang"]
    switch = (
        f'<a class="bar-link" href="?lang={other}" lang="{other}" hreflang="{other}" '
        f'data-test="lang-switch">{esc(w["other_lang_name"])}</a>'
    )
    cta = f'<a class="button" href="/s/000?lang={lang}">{esc(w["cta"])}</a>'
    return brand.header(f"/?lang={lang}", switch + cta)


def mini_shops(seller: dict) -> tuple[str, str, str]:
    """The stand-in shop as it reads in each of its seven languages, plus the chips that switch between them."""
    blocks, chips, ai_chips = [], [], []
    for i, lang in enumerate(shop.LANGS):
        s = shop.strings(lang)
        rows = []
        for product in seller.get("products", []):
            price = product["price"]
            none = price.get("value") is None
            rows.append(
                f'<div class="mini-row">{DATE_SVG.replace("date-dot", "mini-date")}'
                f'<span class="n">{esc(shop.product_name(product, lang))}</span>'
                f'<span class="p{" none" if none else ""}"><bdi>{esc(shop.price_text(price, lang))}</bdi></span></div>'
            )
        on = " on" if i == 0 else ""
        blocks.append(
            f'<div class="mini-shop{on}" lang="{lang}" dir="{s["dir"]}" aria-hidden="{"false" if i == 0 else "true"}">'
            f'<span class="mini-lang">{esc(s["lang_name"])}</span>'
            f'<p class="mini-name">{esc(shop.pick(seller.get("stall_name"), lang))}</p>'
            + "".join(rows)
            + f'<div class="mini-order">{esc(s["order_button"])}</div></div>'
        )
        pressed = "true" if i == 0 else "false"
        chips.append(
            f'<button type="button" class="lang-chip{on}" data-lang-chip lang="{lang}" aria-pressed="{pressed}">'
            f"{esc(s['lang_name'])}</button>"
        )
        ai_chips.append(f'<span class="chip" lang="{lang}">{esc(s["lang_name"])}</span>')
    return "".join(blocks), "".join(chips), "".join(ai_chips)


def ship_rows(w: dict, lang: str = "en") -> str:
    """The four carriers' example test prices for one parcel, through the same parsing as a live answer."""
    from shipping import examples
    from shipping.carriers import ALL
    from shipping.page import price_text
    from shipping.places import parse

    parcel = parse(*SHIP_EXAMPLE)
    rows = []
    for carrier in ALL:
        quote = examples.answer(carrier, parcel)
        if quote.price_aed is None:
            continue
        rows.append(
            f'<li><span class="c">{esc(quote.carrier)}</span><span class="v"><bdi>{esc(price_text(quote.price_aed, lang))}</bdi></span>'
            f'<span class="t">{esc(w["ship_tag"])}</span></li>'
        )
    return "".join(rows)


# The tie: one thread, drawn across the top of each chapter and knotted in the middle, so the chapters read as one
# piece tied together (art.js draws it as the chapter arrives; without it, it is simply there). It is wider than
# any phone: the middle, with the knot, is what a phone shows.
TIE = (
    '<svg class="tie" viewBox="0 0 1440 64" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">'
    '<path class="tie-line" d="M-20 38C120 18 250 54 390 34S600 14 672 34C690 39 704 44 714 38C726 31 724 16 '
    '712 15C700 14 694 28 704 37C716 47 740 44 760 36C850 16 980 52 1110 32S1330 18 1460 36"/>'
    '<circle class="tie-knot" cx="711" cy="28" r="5.5"/></svg>'
)

# The three programmes as stamps: a drawn picture each, in the palette (flat clay, no gradients).
STAMP_ICONS = {
    # a home with a date on the doorstep: productive families
    "maan": '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><path d="M10 30 32 12l22 18v22a3 3 0 0 1-3 3H13a3 3 0 0 1-3-3z" fill="currentColor" opacity=".22"/><path d="M10 30 32 12l22 18" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M26 55V40h12v15" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><g transform="translate(46 47) rotate(18)"><ellipse rx="4.4" ry="6.6" fill="#CA824B"/><ellipse cx="-1.4" cy="-2.6" rx="1.2" ry="2.2" fill="#E2AD7C"/></g></svg>',
    # a palm, for the farm and food entrepreneurs
    "families": '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><path d="M31 58c1-14 2-24 1-34" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round"/><g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M32 22C26 12 16 12 9 17"/><path d="M32 22c-2-8-8-13-16-14"/><path d="M32 22c6-10 16-10 23-5"/><path d="M32 22c2-8 8-13 16-14"/><path d="M32 22c-8-2-15 2-19 9"/><path d="M32 22c8-2 15 2 19 9"/></g><g fill="#CA824B"><ellipse cx="28" cy="27" rx="2.6" ry="3.6"/><ellipse cx="34" cy="28" rx="2.6" ry="3.6"/><ellipse cx="31" cy="31" rx="2.6" ry="3.6"/></g></svg>',
    # the sun over the dunes, for the visitors
    "tourism": '<svg viewBox="0 0 64 64" aria-hidden="true" focusable="false"><circle cx="38" cy="26" r="9" fill="#E2AD7C"/><g stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M38 8v5M53 13l-3.5 3.5M58 27h-5M23 13l3.5 3.5"/></g><path d="M4 48c10-10 22-12 32-4 8-7 17-8 24-2v14H4z" fill="currentColor" opacity=".22"/><path d="M4 48c10-10 22-12 32-4 8-7 17-8 24-2" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>',
}


def footnotes(w: dict) -> dict[str, int]:
    """Each source's number in the Sources drawer, so a number on the page points to its line there."""
    return {key: i + 1 for i, (key, _) in enumerate(w["sources_lines"])}


def fn(key: str, w: dict, sources: dict, label: str = "") -> str:
    """A number's source, beside it: a small numbered mark that opens the source itself (never an underlined
    "Source" link). The same source is line n of the Sources drawer at the foot of the page."""
    n = footnotes(w)[key]
    text = label or dict(w["sources_lines"])[key]
    return (
        f'<a class="fn" href="{attr(sources[key])}" rel="noopener" target="_blank" '
        f'aria-label="{attr(w["fn_label"] + " " + str(n) + ": " + text)}"><span aria-hidden="true">{n}</span></a>'
    )


def events(w: dict, sources: dict) -> str:
    out = []
    for when, what, key in w["events"]:
        out.append(
            f'<li>{DATE_SVG}<span class="when">{esc(when)}</span><span class="what">{esc(what)}'
            f"{fn(key, w, sources)}</span></li>"
        )
    return "".join(out)


def leader(lang: str, all_words: dict) -> str:
    """Al Dhafra's leader, in his own words, as a typographic moment: WAM's official portrait (whole, never
    altered, generated or animated beyond a fade, and never with words or the product over it), his name and
    office as WAM gives them, then the words, the key phrase marked by hand (art.js). English: verbatim from the
    WAM release. Arabic: the official Arabic text, verbatim from the Abu Dhabi Media Office release. Both are cut
    only at the start (an ellipsis), never altered."""
    L, w, sources = all_words["leader"], all_words[lang], all_words["sources"]
    lead, key, emph = L["lead_" + lang], L["key_" + lang], L["emph_" + lang]
    assert emph in key
    before, after = key.split(emph, 1)
    source_key = "leader_ar" if lang == "ar" else "leader"
    quote = (
        f'<blockquote class="leader-q" cite="{attr(sources[source_key])}" data-split>'
        f'<p><span class="lead-in">“…{esc(lead)}</span> <span class="key">{esc(before)}'
        f'<em class="key-phrase" data-mark>{esc(emph)}</em>{esc(after)}”</span></p></blockquote>'
    )
    photo = (
        '<figure class="portrait rv rv-still"><picture>'
        '<source type="image/avif" srcset="/shop/photo/hbz-portrait-360.avif 360w, /shop/photo/hbz-portrait-720.avif 720w" '
        'sizes="(min-width: 900px) 340px, 42vw">'
        '<img src="/shop/photo/hbz-portrait-360.webp" srcset="/shop/photo/hbz-portrait-360.webp 360w, '
        '/shop/photo/hbz-portrait-720.webp 720w" sizes="(min-width: 900px) 340px, 42vw" width="720" height="1129" '
        f'alt="{attr(L["alt_" + lang])}" loading="lazy" decoding="async"></picture>'
        f'<figcaption class="credit">{esc(L["credit_" + lang])}{fn("photo", w, sources)}</figcaption></figure>'
    )
    who = (
        f'<p class="leader-who"><span class="name">{esc(L["name_" + lang])}</span>'
        f'<span class="role">{esc(L["role_" + lang])}</span><span class="when">{esc(L["occasion_" + lang])}</span></p>'
    )
    return (
        f'<section class="field teal leader" id="words" data-test="leader" aria-label="{attr(L["name_" + lang])}">{TIE}'
        f'<div class="leader-in"><div class="leader-id">{photo}{who}</div>{quote}'
        f'<p class="leader-note">{esc(L["note_" + lang])}{fn(source_key, w, sources)}</p></div></section>'
    )


def stamps(lang: str, all_words: dict) -> str:
    """The three programmes Silah serves, as three stamps: a drawn picture, the programme's own words (verbatim,
    a few of them), its name, and one short line on how Silah helps. Sources go to the drawer. The guardrail from
    the story brief stays: Silah serves a goal; it is never part of, endorsed by or delivering a programme."""
    w, sources = all_words[lang], all_words["sources"]
    items = []
    for i, g in enumerate(all_words["goals"]):
        items.append(
            f'<li class="stamp s{i + 1}"><div class="stamp-in">{STAMP_ICONS[g["key"]]}'
            f'<p class="stamp-words" lang="en" dir="ltr">“{esc(g["stamp"])}”</p>'
            f'<p class="stamp-name" lang="en" dir="ltr">{esc(g["stamp_name"])}{fn(g["key"], w, sources)}</p>'
            f'<p class="stamp-line">{esc(g["line_" + lang])}</p></div></li>'
        )
    return (
        f'<section class="field paper goals" data-test="goals" aria-labelledby="goals-h">{TIE}<div class="goals-in">'
        f'<h2 class="display goals-h" id="goals-h">{esc(w["goals_h"])}</h2>'
        f'<ul class="stamps rv rv-still">{"".join(items)}</ul><p class="goals-rule">{esc(w["goals_rule"])}</p></div></section>'
    )


def about(w: dict, sources: dict, lang: str) -> str:
    """Every source of the page together in one small drawer at the foot, numbered as the small marks beside the
    numbers. No notes panel: the one honesty line is the footer (owner's decision, 16 Dec 2026)."""
    links = "".join(
        f'<li><a href="{attr(sources[key])}" rel="noopener" target="_blank">{esc(text)}</a></li>'
        for key, text in w["sources_lines"]
    )
    drawer = (
        f'<details class="sources" id="sources" data-test="sources"><summary>{esc(w["sources_drawer"])}'
        f' <span class="count">{len(w["sources_lines"])}</span></summary><ol>{links}</ol></details>'
    )
    return (
        f'<section class="about sources-only" id="about" data-test="about" lang="{lang}" '
        f'dir="{"rtl" if lang == "ar" else "ltr"}"><div class="about-in">{drawer}</div></section>'
    )


def render_home(fixture: bool, lang: str | None = None) -> str:
    """The story: the tie, the pain, the product shown, where the AI is, why it matters, and one call to action."""
    lang = pick_home_lang(lang)
    all_words = words()
    w, sources = all_words[lang], all_words["sources"]
    seller = catalogue.standin_seller()
    product = seller["products"][0]
    message = order.message_ar(
        market=seller["market"]["name_ar"],
        product=shop.product_name(product, "ar"),
        unit=(product.get("unit_label") or {}).get("ar", ""),
        code=EXAMPLE_CODE,
    )
    gloss = order.gloss_en(
        market=seller["market"]["name_en"],
        product=shop.product_name(product, "en"),
        unit=(product.get("unit_label") or {}).get("en", ""),
        code=EXAMPLE_CODE,
    )
    shops, chips, ai_chips = mini_shops(seller)
    gloss_heard = w.get("ai_heard_gloss") or ""
    values = {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "title": esc(w["title"]),
        "description": attr(w["description"]),
        "styles": brand.styles("rtl" if lang == "ar" else "ltr"),
        "band": shop.band(fixture),
        "header": header(lang, w),
        "film": film.block(lang),
        "hero_mark": brand.hero_mark(),
        "voice_quote": esc(all_words["voice_quote_ar"]),
        "wave": WAVE,
        "mini_shops": shops,
        "lang_ticker": chips,
        "lang_chips": ai_chips,
        "order_ar": esc(message).replace(EXAMPLE_CODE, f'<bdi class="nowrap">{EXAMPLE_CODE}</bdi>', 1),
        "order_en": esc(gloss),
        "ship_rows": ship_rows(w, lang),
        "ai_heard_gloss": f'<span class="heard-gloss" lang="en" dir="ltr">{esc(gloss_heard)}</span>' if gloss_heard else "",
        "events": events(w, sources),
        "leader": leader(lang, all_words),
        "goals": stamps(lang, all_words),
        "tie": TIE,
        "fn_visitors": fn("visitors", w, sources),
        "fn_hotels": fn("hotels", w, sources),
        "fn_keep": fn("keep", w, sources),
        "fn_dalma": fn("dalma", w, sources),
        "about": about(w, sources, lang),
        "twin": twin.render_twin(lang),
        "footer": shop.footer(lang),
    }
    for key, text in w.items():
        if isinstance(text, str) and key not in values:
            values[key] = attr(text) if key.startswith("alt_") else esc(text)
    return shop.fill(shop.template("home.html"), values)


def render_sellers(fixture: bool, lang: str | None = None) -> str:
    """For sellers: what she does (three steps), what it costs (nothing), and the demo shop."""
    lang = pick_home_lang(lang)
    all_words = words()
    w, sources = all_words[lang], all_words["sources"]
    steps = "".join(
        f"<li>{icon}<h2>{esc(head)}</h2><p>{esc(body)}</p></li>"
        for icon, (head, body) in zip(SELLER_ICONS, w["sellers_steps"])
    )
    terms = "".join(f"<li>{esc(t)}</li>" for t in w["sellers_terms"])
    values = {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "styles": brand.styles("rtl" if lang == "ar" else "ltr"),
        "band": shop.band(fixture),
        "header": header(lang, w),
        "steps": steps,
        "terms": terms,
        "about": about(w, sources, lang),
        "footer": shop.footer(lang),
    }
    for key in ("sellers_title", "sellers_h1", "sellers_sub", "sellers_back", "cta"):
        values[key] = esc(w[key])
    values["alt_home"] = attr(w["alt_home"])
    values["sellers_sub"] = attr(w["sellers_sub"])
    return shop.fill(shop.template("sellers.html"), values)
