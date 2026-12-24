"""The home page at / and the sellers page at /sellers, in English and Arabic.

Words live in web/shop/i18n/home.json (the Arabic is a draft no native speaker has read). Everything the home
page shows of the product is the product's own output, read here at render time: the sample seller's products,
prices and the words that made them (data/sellers/S-00.json through server/catalogue.py) and her voice note's own
loudness and phrase times (web/shop/standin/S-00/voice.json). So the page can never drift from what the product does.
"""

from __future__ import annotations

import json
from functools import lru_cache
from html import escape

from server import brand, catalogue, shop

HOME_LANGS = ("en", "ar")

# What the pages may say about Silah's call, everywhere at once: the headline, the line under the button, the label
# beside "Silah calls her" and the sellers page's first step.
#   "coming"  no real seller has been called: "In rehearsal"
#   "today"   a real call has made a shop: "Works today"
# Change it only in the commit that records the first real call in docs/proof/PHONE-LIVE-TESTS.md, under the heading
# "## First real call" (tests/server/test_home_story.py holds the two together).
CALL_STATE = "coming"
CALL_STATES = ("coming", "today")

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
    # her customer's message, with its order code
    '<svg viewBox="0 0 44 44" aria-hidden="true" focusable="false"><rect x="2" y="6" width="40" height="30" rx="12" '
    'fill="#F0E3D2"/><path d="M34 36l2 6-8-6z" fill="#F0E3D2"/><g stroke="#486E4E" stroke-width="3" '
    'stroke-linecap="round"><path d="M12 15h20M12 21.5h14"/></g><path d="M12 28.5h9" stroke="#CA824B" stroke-width="4" '
    'stroke-linecap="round"/></svg>',
)


PLAY = (
    '<svg viewBox="0 0 20 20" aria-hidden="true"><path class="i-play" d="M6.4 3.6v12.8L16.4 10z" fill="currentColor"/>'
    '<path class="i-pause" d="M5 4h3.4v12H5zM11.6 4H15v12h-3.4z" fill="currentColor"/></svg>'
)
CHEVRON = (
    '<svg viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5 6 6.5l5-5" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
# What the demonstration on the home page says about itself, on screen for as long as it plays.
REHEARSAL_NOTE = ("Rehearsal. Sample seller, machine voice.", "تجربة. بائعة نموذجية، صوت آلي.")


@lru_cache(maxsize=None)
def words() -> dict:
    return json.loads((shop.SHOP / "i18n" / "home.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def voice() -> dict:
    """The sample voice note, measured: its loudness, and when each phrase is said."""
    return json.loads((shop.SHOP / "standin" / "S-00" / "voice.json").read_text(encoding="utf-8"))


def pick_home_lang(lang: str | None) -> str:
    return lang if lang in HOME_LANGS else "en"


def esc(text: str) -> str:
    return escape(text, quote=False)


def attr(text: str) -> str:
    return escape(text, quote=True)


def by_call_state(texts: dict) -> str:
    """The version of a line that is true today. A setting nobody wrote words for is an error, never a guess."""
    if CALL_STATE not in CALL_STATES:
        raise ValueError(f"CALL_STATE is {CALL_STATE!r}, not one of {CALL_STATES}")
    return texts[CALL_STATE]


def header(lang: str, w: dict) -> str:
    """The sellers page's bar: the shared one, with the other language and her shop at its end."""
    other = w["other_lang"]
    switch = (
        f'<a class="bar-link" href="?lang={other}" lang="{other}" hreflang="{other}" '
        f'data-test="lang-switch">{esc(w["other_lang_name"])}</a>'
    )
    cta = f'<a class="button" href="/s/000?lang={lang}">{esc(w["cta"])}</a>'
    return brand.header(f"/?lang={lang}", switch + cta)


def home_header(lang: str, w: dict) -> str:
    """The home page's bar: the mark, and one language control that works without a script."""
    items = "".join(
        f'<li><a href="/?lang={code}" lang="{code}" hreflang="{code}"{" aria-current=page" if code == lang else ""}>'
        f'{esc(shop.strings(code)["lang_name"])}</a></li>'
        for code in ("ar", "en")
    )
    return (
        f'<header class="top" data-test="bar">{brand.mark(f"/?lang={lang}")}<details class="lang" data-test="lang-switch">'
        f'<summary><span class="sr">{esc(w["language"])}: </span>{esc(shop.strings(lang)["lang_name"])}{CHEVRON}</summary>'
        f"<ul>{items}</ul></details></header>"
    )


def sources_shown(lang: str) -> tuple[str, ...]:
    """The home page's sources, in the order their numbers appear on it."""
    return ("visitors", "leader_ar" if lang == "ar" else "leader", "photo")


def fn(key: str, lang: str) -> str:
    """A number's source, beside it: a small numbered mark that opens the source itself (never an underlined
    "Source" link). The same source is line n of the Sources drawer at the foot of the page."""
    all_words = words()
    w, n = all_words[lang], sources_shown(lang).index(key) + 1
    label = f'{w["fn_label"]} {n}: {dict(w["sources_lines"])[key]}'
    return (
        f'<a class="fn" href="{attr(all_words["sources"][key])}" rel="noopener" target="_blank" '
        f'aria-label="{attr(label)}"><i>{n}</i></a>'
    )


def sources(lang: str) -> str:
    """Every source of the page in one drawer, numbered as the small marks are, and under them the one sentence that
    names every other place AI is used (docs/RULES.md section 5)."""
    all_words = words()
    w = all_words[lang]
    names = dict(w["sources_lines"])
    links = "".join(
        f'<li><a href="{attr(all_words["sources"][key])}" rel="noopener" target="_blank">{esc(names[key])}</a></li>'
        for key in sources_shown(lang)
    )
    return (
        f'<details class="src" data-test="sources"><summary>{esc(w["sources_drawer"])}</summary><ol>{links}</ol>'
        f'<p>{esc(w["ai_everywhere"])}</p></details>'
    )


def leader(lang: str) -> str:
    """Al Dhafra's leader, in his own words: WAM's official portrait (whole, never altered, generated or animated,
    and never with words or the product over it), his name, his office and the real occasion, so nobody can read the
    words as being about Silah; then the words, their key phrase underlined. English: verbatim from the WAM release.
    Arabic: the official Arabic text, verbatim from the Abu Dhabi Media Office release. Both are cut only at the
    start (an ellipsis), never altered."""
    all_words = words()
    L = all_words["leader"]
    source_key = sources_shown(lang)[1]
    key, emph = L["key_" + lang], L["emph_" + lang]
    before, after = key.split(emph, 1)
    opens, closes = ("«", "»") if lang == "ar" else ("“", "”")
    name = esc(L["name_" + lang]).replace("آل نهيان", "آل&nbsp;نهيان").replace("Al Nahyan", "Al&nbsp;Nahyan")
    return (
        f'<section class="lead" data-test="leader" aria-label="{attr(L["name_" + lang])}">'
        '<figure><picture><source type="image/avif" srcset="/shop/photo/hbz-portrait-360.avif">'
        '<img src="/shop/photo/hbz-portrait-360.webp" width="360" height="564" '
        f'alt="{attr(L["alt_" + lang])}" loading="lazy" decoding="async"></picture></figure>'
        f'<p class="lead-n"><b>{name}</b>{esc(L["role_" + lang])}. {esc(L["occasion_" + lang])}{fn(source_key, lang)}</p>'
        f'<blockquote cite="{attr(all_words["sources"][source_key])}"><p>{opens}…{esc(before)}<em>{esc(emph)}</em>'
        f"{esc(after)}{closes}</p></blockquote>"
        f'<p class="lead-s">{esc(L["note_" + lang])} {esc(L["credit_" + lang])}{fn("photo", lang)}</p></section>'
    )


def price_line(product: dict, lang: str) -> str:
    value = shop.number_text(product["price"]["value"])
    return (
        f'<p class="price-line"><span>{esc(shop.product_name(product, lang))}<small>{esc(shop.product_unit(product, lang))}'
        f'</small></span><b><bdi>{value}</bdi> <small>{esc(shop.strings(lang)["currency"])}</small></b></p>'
    )


def says(product: dict, transcript: str) -> str:
    """Her own sentence for one product, cut from the voice note's transcript, the words for the price marked."""
    price = product["quotes"]["price"]
    end = transcript.index(price, transcript.index(product["quotes"]["name"]))
    start = max(transcript.rfind(mark, 0, transcript.index(product["quotes"]["name"])) for mark in ".؟") + 1
    return f"{esc(transcript[start:end].strip())} <b>{esc(price)}</b>"


def play_data(seller: dict, lang: str) -> str:
    """What home.js needs to play the sample voice note while the shop builds itself: the product's own output."""
    v = voice()
    strings = {code: shop.strings(code) for code in shop.LANGS}
    data = {
        "lang": lang,
        "note": REHEARSAL_NOTE,
        "peaks": v["loudness"],
        "segs": [[a, b, v["said"]["ar"][i], product] for i, (a, b, product) in enumerate(v["phrases"])],
        # the English page says in small English what she is saying; the Arabic page needs no caption
        "caps": [[a, v["said"]["en"][i]] for i, (a, _b, _product) in enumerate(v["phrases"])] if lang == "en" else [],
        "prods": [
            {
                "id": p["product_id"],
                "names": p["names"],
                "unit_label": p.get("unit_label") or {},
                "price": {"value": p["price"]["value"]},
                "name_quote": p["quotes"]["name"],
                "price_quote": p["quotes"]["price"],
            }
            for p in seller["products"]
        ],
        "langs": [[code, s["lang_name"]] for code, s in strings.items()],
        "curs": {code: s["currency"] for code, s in strings.items()},
        "asks": {code: s["price_not_stated"] for code, s in strings.items()},
    }
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def preload(lang: str) -> str:
    faces = ("rubik-arabic", "rubik-latin") if lang == "ar" else ("rubik-latin",)
    return "".join(
        f'<link rel="preload" href="/shop/fonts/{face}.woff2" as="font" type="font/woff2" crossorigin>' for face in faces
    )


def render_home(fixture: bool, lang: str | None = None) -> str:
    """The phone that becomes her shop; the visits; one price tied to the words that made it; the sticker; the scan;
    the leader's words; free."""
    lang = pick_home_lang(lang)
    w = words()[lang]
    seller = catalogue.standin_seller()
    product = seller["products"][0]
    values = {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "description": attr(w["description"]),
        "preload": preload(lang),
        "header": home_header(lang, w),
        "play": PLAY,
        "voice_label": attr(shop.strings(lang)["voice_heading_sample"]),
        "call_state": CALL_STATE,
        "home_h1": esc(by_call_state(w["home_h1"])),
        "home_note": esc(by_call_state(w["home_note"])),
        "call_flag": esc(by_call_state(w["call_flag"])),
        "fn_visitors": fn("visitors", lang),
        "says": says(product, seller["transcript_ar"]),
        "price_line": price_line(product, lang),
        "tongues": "".join(
            f'<li><a href="/s/000?lang={code}" lang="{code}" hreflang="{code}">{esc(shop.strings(code)["lang_name"])}</a></li>'
            for code in shop.LANGS
        ),
        "leader": leader(lang),
        "sources": sources(lang),
        "footer": shop.footer(lang).replace('class="foot"', 'class="foot night"', 1),
        "data": play_data(seller, lang),
    }
    for key, text in w.items():
        if isinstance(text, str) and key not in values:
            values[key] = attr(text) if key.startswith("alt_") else esc(text)
    return shop.fill(shop.template("home.html"), values)


def render_sellers(fixture: bool, lang: str | None = None) -> str:
    """For sellers: what she does (three steps), what it costs (nothing), and her shop."""
    lang = pick_home_lang(lang)
    w = words()[lang]
    bodies = [body for _, body in w["sellers_steps"]]
    bodies[0] += " " + by_call_state(w["sellers_record"])
    steps = "".join(
        f"<li>{icon}<h2>{esc(head)}</h2><p>{esc(body)}</p></li>"
        for icon, (head, _), body in zip(SELLER_ICONS, w["sellers_steps"], bodies)
    )
    terms = "".join(f"<li>{esc(t)}</li>" for t in w["sellers_terms"])
    values = {
        "lang": lang,
        "dir": "rtl" if lang == "ar" else "ltr",
        "styles": brand.styles("rtl" if lang == "ar" else "ltr"),
        "header": header(lang, w),
        "steps": steps,
        "terms": terms,
        "footer": shop.footer(lang),
    }
    for key in ("sellers_title", "sellers_h1", "sellers_sub", "sellers_back", "cta"):
        values[key] = esc(w[key])
    values["alt_home"] = attr(w["alt_home"])
    values["sellers_sub"] = attr(w["sellers_sub"])
    return shop.fill(shop.template("sellers.html"), values)
