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

from server import brand, catalogue, order, shop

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
    # the sticker on a box
    '<svg viewBox="0 0 44 44" aria-hidden="true" focusable="false"><rect x="3" y="12" width="38" height="26" rx="4" '
    'fill="#F0E3D2"/><circle cx="22" cy="25" r="9.5" fill="#FCFAF6" stroke="#486E4E" stroke-width="2"/>'
    '<ellipse cx="19.5" cy="26" rx="2.2" ry="3.3" fill="#CA824B" transform="rotate(20 19.5 26)"/><ellipse cx="24.5" '
    'cy="26" rx="2.2" ry="3.3" fill="#CA824B" transform="rotate(-20 24.5 26)"/><path d="M20.4 22.6q1.6-2 3.2 0" '
    'fill="none" stroke="#9C5E2E" stroke-width=".9" stroke-linecap="round"/></svg>',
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


def ship_rows(w: dict) -> str:
    """The four carriers' example test prices for one parcel, through the same parsing as a live answer."""
    from shipping import examples
    from shipping.carriers import ALL
    from shipping.places import parse

    parcel = parse(*SHIP_EXAMPLE)
    rows = []
    for carrier in ALL:
        quote = examples.answer(carrier, parcel)
        if quote.price_aed is None:
            continue
        rows.append(
            f'<li><span class="c">{esc(quote.carrier)}</span><span class="v"><bdi>AED {quote.price_aed:,.2f}</bdi></span>'
            f'<span class="t">{esc(w["ship_tag"])}, {esc(w["ship_example"])}</span></li>'
        )
    return "".join(rows)


def events(w: dict, sources: dict) -> str:
    out = []
    for when, what, key in w["events"]:
        out.append(
            f"<li>{DATE_SVG}<span><span class=\"when\">{esc(when)}</span>"
            f'<a class="what" href="{attr(sources[key])}" rel="noopener" target="_blank">{esc(what)}</a></span></li>'
        )
    return "".join(out)


def leader_card(lang: str, all_words: dict) -> str:
    """The leader's words on a plain card: text only, credited, with its source. Never a photograph and never an
    illustrated or animated likeness (tatweer/story/STORY-BRIEF.md section 6). The English is verbatim from the
    WAM release; on the Arabic page our working translation comes first, labelled as ours, then the original."""
    leader, sources, w = all_words["leader"], all_words["sources"], all_words[lang]
    original = f'<blockquote class="q-text" lang="en" dir="ltr">“{esc(leader["quote"])}”</blockquote>'
    if lang == "ar":
        body = (
            f'<blockquote class="q-text" lang="ar" dir="rtl">{esc(leader["translation_ar"])}</blockquote>'
            f'<p class="q-note">{esc(leader["translation_note_ar"])}</p>'
            + original.replace('class="q-text"', 'class="q-text q-original"', 1)
        )
        who, when, source = leader["who_ar"], leader["occasion_ar"], leader["source_ar"]
    else:
        body = original
        who, when, source = leader["who_en"], leader["occasion_en"], leader["source_en"]
    return (
        f'<figure class="quote-card rv" data-test="leader"><p class="q-kicker">{esc(w["leader_kicker"])}</p>{body}'
        f'<figcaption><span class="q-who">{esc(who)}</span><span class="q-when">{esc(when)}</span>'
        f'<a href="{attr(sources["leader"])}" rel="noopener" target="_blank">{esc(source)}</a></figcaption></figure>'
    )


def goals(lang: str, all_words: dict) -> str:
    """The three programmes Silah serves, each goal copied verbatim from its source, with the brief's guardrail:
    Silah serves a goal, it is never part of, endorsed by or delivering a programme."""
    w, sources = all_words[lang], all_words["sources"]
    cards = []
    for g in all_words["goals"]:
        cards.append(
            f'<li><b lang="en" dir="ltr">{esc(g["name"])}</b><span class="g-owner">{esc(g["owner_" + lang])}</span>'
            f'<span class="g-goal"><span class="g-label">{esc(w["goal_label"])}</span> '
            f'<span lang="en" dir="ltr">{esc(g["goal"])}</span></span>'
            f'<span class="g-serve"><span class="g-label">{esc(w["serve_label"])}</span> {esc(g["serve_" + lang])}</span>'
            f'<a href="{attr(sources[g["key"]])}" rel="noopener" target="_blank">{esc(w["source_word"])}</a></li>'
        )
    return (
        f'<div class="goals rv" data-test="goals"><h3 class="display goals-h">{esc(w["goals_h"])}</h3>'
        f'<ul class="why-goals">{"".join(cards)}</ul><p class="goals-rule">{esc(w["goals_rule"])}</p></div>'
    )


def about(w: dict, sources: dict, lang: str) -> str:
    lines = [f"<p>{esc(line)}</p>" for line in w["about"]]
    links = "".join(
        f'<li><a href="{attr(sources[key])}" rel="noopener" target="_blank">{esc(text)}</a></li>'
        for key, text in w["sources_lines"]
    )
    lines.append(
        f'<div class="sources"><p class="sources-title">{esc(w["sources_title"])}</p><ul>{links}</ul></div>'
    )
    return brand.about(w["about_title"], lines, lang, "rtl" if lang == "ar" else "ltr")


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
        "hero_mark": brand.hero_mark(),
        "voice_quote": esc(all_words["voice_quote_ar"]),
        "wave": WAVE,
        "mini_shops": shops,
        "lang_ticker": chips,
        "lang_chips": ai_chips,
        "order_ar": esc(message).replace(EXAMPLE_CODE, f'<bdi class="nowrap">{EXAMPLE_CODE}</bdi>', 1),
        "order_en": esc(gloss),
        "ship_rows": ship_rows(w),
        "ai_heard_gloss": f'<span class="heard-gloss" lang="en" dir="ltr">{esc(gloss_heard)}</span>' if gloss_heard else "",
        "events": events(w, sources),
        "leader": leader_card(lang, all_words),
        "why_goals": goals(lang, all_words),
        "src_hotels": attr(sources["hotels"]),
        "src_keep": attr(sources["keep"]),
        "src_visitors": attr(sources["visitors"]),
        "src_dalma": attr(sources["dalma"]),
        "about": about(w, sources, lang),
        "footer": shop.footer(),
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
        "footer": shop.footer(),
    }
    for key in ("sellers_title", "sellers_h1", "sellers_sub", "sellers_back", "cta"):
        values[key] = esc(w[key])
    values["alt_home"] = attr(w["alt_home"])
    values["sellers_sub"] = attr(w["sellers_sub"])
    return shop.fill(shop.template("sellers.html"), values)
