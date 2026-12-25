"""Render the one-page shop, the sample's order page and the plain notice pages.

Templates live in web/shop/ (index.html, demo-order.html, order.html, notice.html) with
{{slot}} markers; interface strings in web/shop/i18n/<lang>.json. Every value
from a catalogue is escaped. Seven visitor languages (ar, en, hi, ur, ml, ru,
zh); ar and ur are right to left (their i18n file says dir rtl). Every string
and translation not checked by a native speaker carries the machine-translation
note. The "listen" audio is pre-generated and committed next to the stand-in
(web/shop/standin/<code>/listen.json); the page never calls a provider. The
sample voice note's loudness, phrase times and words are measured once and
committed beside it (voice.json).
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import quote

from server import brand, demo, order

ROOT = Path(__file__).resolve().parent.parent
SHOP = ROOT / "web" / "shop"
LANGS = ("ar", "en", "hi", "ur", "ml", "ru", "zh")


def esc(text: str) -> str:
    """Escape text for an element's content (quotes need no escaping there)."""
    return escape(text, quote=False)


SLOT = re.compile(r"\{\{(\w+)\}\}")


@lru_cache(maxsize=None)
def strings(lang: str) -> dict:
    return json.loads((SHOP / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def phone_strings() -> dict:
    """The phone-first words (web/shop/i18n/phone.json), every language."""
    return json.loads((SHOP / "i18n" / "phone.json").read_text(encoding="utf-8"))


def phone_text(lang: str, key: str) -> str:
    return phone_strings().get(lang, {}).get(key) or phone_strings()["en"][key]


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


def footer(lang: str = "en", sample: bool = False) -> str:
    """The one small line at the foot of every page, in the page's language. The sample shop says it is one."""
    s = strings(lang if lang in LANGS else "en")
    return f'<footer class="foot" data-test="foot"><p>{esc(s["footer_sample" if sample else "footer"])}</p></footer>'


# ---------- What the shop and order pages share (the final design, 23 December 2026) ----------

CHEVRON = ('<svg viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5 6 6.5l5-5" fill="none" stroke="currentColor" '
           'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
ARROW = ('<svg class="arrow" viewBox="0 0 24 14" aria-hidden="true"><path d="M1 7h21M16 1l6 6-6 6" fill="none" '
         'stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')
PLAY = ('<svg viewBox="0 0 20 20" aria-hidden="true"><path class="i-play" d="M6.4 3.6v12.8L16.4 10z" fill="currentColor"/>'
        '<path class="i-pause" d="M5 4h3.4v12H5zM11.6 4H15v12h-3.4z" fill="currentColor"/></svg>')
PLUS = ('<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h12M10 4v12" stroke="currentColor" '
        'stroke-width="2.6" stroke-linecap="round"/></svg>')
MINUS = ('<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h12" stroke="currentColor" stroke-width="2.6" '
         'stroke-linecap="round"/></svg>')
BEAD = ('<svg class="bead" viewBox="-2.4 -3.3 4.8 6.6" aria-hidden="true"><ellipse class="b" rx="1.85" ry="2.85"/>'
        '<ellipse class="s" cx="-.6" cy="-1.2" rx=".5" ry=".95"/></svg>')
FONTS = {"ar": ("rubik-latin", "rubik-arabic"), "ur": ("rubik-latin", "noto-sans-arabic")}  # each page fetches only its own faces first


def head_styles(lang: str, *css: str) -> str:
    """The head's fonts and styles for the shop and order pages: the brand tokens, the shared base, the page's own."""
    fonts = "".join(f'<link rel="preload" href="/shop/fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>'
                    for f in FONTS.get(lang, ("rubik-latin",)))
    return fonts + "".join(f'<link rel="stylesheet" href="/shop/{f}">' for f in ("brand/brand.css", "base.css", *css))


def address(path: str, **query: str | None) -> str:
    """A link on this site; a value of None is left out. Order lists stay readable: khalas-dates:2,date-syrup:1."""
    parts = "&".join(f"{k}={quote(str(v), safe=':,-')}" for k, v in query.items() if v is not None)
    return f"{path}?{parts}" if parts else path


def home_href(lang: str) -> str:
    return f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}"


def top_bar(lang: str, path: str = "", **keep: str | None) -> str:
    """The header: the mark, and one language control that opens without JavaScript. `keep` travels in every
    language link, so a change of language never loses the order."""
    switch = ""
    if path:
        items = "".join(
            f'<li><a href="{escape(address(path, **keep, lang=code))}" lang="{code}" hreflang="{code}" data-lang="{code}"'
            f'{" aria-current=" + chr(34) + "page" + chr(34) if code == lang else ""}>{esc(strings(code)["lang_name"])}</a></li>'
            for code in LANGS)
        switch = (f'<details class="lang" data-test="langs"><summary><span class="sr">{esc(strings(lang)["language"])}: </span>'
                  f'{esc(strings(lang)["lang_name"])}{CHEVRON}</summary><ul>{items}</ul></details>')
    return f'<header class="top" data-test="bar">{brand.mark(home_href(lang))}{switch}</header>'


def for_script(data: dict) -> str:
    """window.DATA for the page's script. A seller's words can never close the script tag."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for char in "<>&\u2028\u2029":
        text = text.replace(char, f"\\u{ord(char):04x}")
    return f"<script>window.DATA={text}</script>"


def is_sample(seller: dict | None) -> bool:
    """The invented seller, Umm Hamad: her clay face and her machine voice belong to her shop alone."""
    return (seller or {}).get("seller_code") == "S-00"


def dates_svg() -> str:
    """The two tied dates alone, cut from the drawn mark: Silah's end of the thread."""
    mark = brand.mark_svg()
    drawn = mark[mark.index("</title>") + 8: mark.index('<g class="m-words"')]
    return f'<svg viewBox="-13.3 -4.3 10.2 8.7" aria-hidden="true">{drawn}</svg>'


def face_html(seller: dict | None) -> str:
    """Umm Hamad's face on the sample; on any other shop the first letter of its Arabic name, never a photograph."""
    if is_sample(seller):
        return ('<img src="/shop/art/umm-hamad-face-232.webp" alt="" width="232" height="232" fetchpriority="high">')
    name = pick((seller or {}).get("stall_name"), "ar").strip()
    letter = re.sub(r"^(أم\s+|ال)", "", name)[:1]
    return f'<b class="ini" lang="ar" aria-hidden="true">{esc(letter)}</b>'


def line_html(name: str, unit: str, price: float | None, count: int, lang: str, asked: int | None = None) -> str:
    """One line of an order. `asked`: she can make fewer, so the count the buyer asked for is struck through."""
    s = strings(lang)
    struck = f"<s>{asked}</s>" if asked and asked != count else ""
    cost = (f'<bdi class="ask">{esc(s["price_not_stated"])}</bdi>' if price is None
            else f"<bdi>{order.amount(price * count)} {esc(s['currency'])}</bdi>")
    small = f"<small>{esc(unit)}</small>" if unit else ""
    return f"<li><b>{count}</b><span>{struck}{esc(name)}{small}</span>{cost}</li>"


def lines_html(items: list[tuple[dict, int]], lang: str) -> str:
    rows = "".join(line_html(product_name(p, lang), product_unit(p, lang), p["price"].get("value"), n, lang) for p, n in items)
    return f'<ul class="o-lines" data-test="order-lines">{rows}</ul>'


def total_html(items: list[tuple[dict, int]], lang: str) -> str:
    """The sum, once there is more than one line to add. A product with no price is never counted as nothing."""
    s = strings(lang)
    priced = [p["price"]["value"] * n for p, n in items if p["price"].get("value") is not None]
    if len(items) < 2 or not priced:
        return ""
    ask = f"<small>+ {esc(s['price_not_stated'])}</small>" if len(priced) < len(items) else ""
    return (f'<p class="o-sum" data-test="order-total"><span>{esc(s["total"])}</span>'
            f"<bdi>{order.amount(sum(priced))} {esc(s['currency'])}{ask}</bdi></p>")


def lang_links(path: str, lang: str) -> str:
    """The row of seven languages on the Runner's page."""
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


def price_html(price: dict, lang: str) -> str:
    s = strings(lang)
    if price.get("value") is None:
        return f'<span class="price ask" data-test="price">{esc(s["price_not_stated"])}</span>'
    return f'<span class="price" data-test="price"><bdi>{number_text(price["value"])}</bdi> <small>{esc(s["currency"])}</small></span>'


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
    return (
        f'<button type="button" class="link listen" data-test="listen-button" data-src="/{escape(folder)}/{escape(entry["file"])}" '
        f'aria-pressed="false">{PLAY}<span>{esc(s["listen_button"])}</span></button>'
    )


@lru_cache(maxsize=None)
def _measured(folder: str) -> dict:
    path = SHOP.parent / folder / "voice.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def voice_facts(seller: dict) -> dict:
    """What was measured from the sample's own voice note (voice.json): its loudness, when each phrase is said and
    the phrases in seven languages. {} for every other note: nothing is drawn or timed that was not measured."""
    folder, _, name = str(seller.get("voice_note") or "").rpartition("/")
    facts = _measured(folder) if folder.startswith("shop/standin/") else {}
    return facts if facts.get("audio") == name else {}


def phrases(seller: dict, lang: str) -> list[list]:
    """[start, end, her words in the reader's language, the product they name or None]."""
    facts = voice_facts(seller)
    said = facts.get("said", {}).get(lang, [])
    return [[a, b, words, product] for (a, b, product), words in zip(facts.get("phrases", []), said)]


def wave(loudness: tuple[float, ...], w: int = 300, h: int = 36, n: int = 66) -> str:
    """Her voice note as one thread: the recording's own loudness, never a drawn pattern. A note nobody has measured
    is a straight thread."""
    if loudness:
        step, k = w / n, len(loudness) / n
        pts = []
        for i in range(n + 1):
            a = max(loudness[int(i * k): int((i + 1) * k)] or [0])
            pts.append((round(i * step, 1), round(h / 2 + (1 if i % 2 else -1) * (1 + a * (h / 2 - 3)), 1)))
        d = f"M{pts[0][0]} {h / 2}" + "".join(
            f"Q{pts[i][0]} {pts[i][1]} {round((pts[i][0] + pts[i + 1][0]) / 2, 1)} {round((pts[i][1] + pts[i + 1][1]) / 2, 1)}"
            for i in range(n)) + f"L{w} {h / 2}"
    else:
        d = f"M0 {h / 2}L{w} {h / 2}"
    return (f'<svg class="wave" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true"><clipPath id="vc">'
            f'<rect width="0" height="{h}"/></clipPath><path class="w0" d="{d}"/><path class="w1" d="{d}" clip-path="url(#vc)"/></svg>')


def voice_html(seller: dict, lang: str, standin: bool) -> str:
    """The top of a shop whose seller lets visitors hear her: her face plays her voice where it is."""
    if not (seller.get("voice_playable") is True and seller.get("voice_note")):
        return ""  # she did not agree that visitors may hear her voice: her words show as text only
    s = strings(lang)
    facts = voice_facts(seller)
    # The sample shop's note is a machine voice, and says so. A real seller's note is her own voice.
    sample = standin or bool(facts)
    label = escape(s["voice_heading_sample" if sample else "voice_heading"])
    under = s["sample" if sample else "voice_heading"]
    src = escape(f"/{seller['voice_note']}")
    seconds = facts.get("seconds")
    length = f' data-len="{seconds}"' if seconds else ""
    clock = f"{int(seconds) // 60}:{int(seconds) % 60:02d}" if seconds else ""
    return (
        f'<section class="maker stitch" data-voice data-test="voice" data-box="300"{length}>'
        f'<button type="button" class="face speak" data-play aria-pressed="false" aria-label="{label}">{face_html(seller)}'
        f'<span class="playdot">{PLAY}</span></button>'
        f'<div class="m-in"><h1 data-test="stall-name">{esc(pick(seller.get("stall_name"), lang))}</h1>'
        f'<p class="m-s"><span data-label>{esc(under)}</span><span data-said hidden></span></p></div>'
        f'<div class="vt">{wave(tuple(facts.get("loudness", ())))}'
        f'<input type="range" min="0" max="{seconds or 0}" step="0.1" value="0" aria-label="{label}">{BEAD}</div>'
        f'<span class="v-time" data-time>{clock}</span>'
        f'<audio preload="none" src="{src}" data-test="voice-audio" lang="ar"></audio>'
        '<noscript><style>.vt,.v-time,.playdot,.listen{display:none!important}</style>'
        f'<audio class="nojs" controls preload="none" src="{src}"></audio></noscript></section>'
    )


def bare_html(seller: dict, lang: str, about: str, sample: bool) -> str:
    """The top of a shop with no voice to play (made on the phone, or she did not agree): her name and her words."""
    s = strings(lang)
    line = f'<p class="m-s">{esc(s["sample_shop"])}</p>' if sample else ""
    return (f'<section class="maker bare stitch"><h1 data-test="stall-name">{esc(pick(seller.get("stall_name"), lang))}</h1>'
            f'{line}<p class="m-about" data-test="description">{esc(about)}</p></section>')


FIELDS = ("frond", "sandink", "teal", "palm")


def product_html(product: dict, lang: str, place: int = 0) -> str:
    name, unit = product_name(product, lang), product_unit(product, lang)
    if product.get("photo"):
        picture = f'<img src="/{escape(product["photo"])}" alt="" width="240" height="240" decoding="async">'
    else:  # a shop made on the phone has no photograph: the Arabic name she heard read back and said yes to stands in
        # its place. Never her raw words (quotes): they are not in the read-back, so she approved none of them.
        words = (product.get("names") or {}).get("ar") or name
        picture = f'<span class="said-tile {FIELDS[place % len(FIELDS)]}" lang="ar" dir="rtl" aria-hidden="true">{esc(words)}</span>'
    code, less, more = escape(product["product_id"]), phone_text(lang, "form_less"), phone_text(lang, "form_more")
    # Without JavaScript the plus is a submit button, so it still orders one through the old address (?p=).
    return (
        f'<li class="p" data-id="{code}">{picture}<div class="p-in"><h2 class="p-n"><span>{esc(name)}</span></h2>'
        f'<p class="p-u">{esc(unit)}</p><div class="p-b">{price_html(product["price"], lang)}<span class="step">'
        f'<button type="button" class="minus" aria-label="{escape(less)}: {escape(name)}" hidden>{MINUS}</button>'
        '<output aria-live="polite" hidden>0</output>'
        f'<button type="submit" name="p" value="{code}" class="plus" aria-label="{escape(more)}: {escape(name)}">{PLUS}</button>'
        "</span></div></div></li>"
    )


def about_text(seller: dict, lang: str) -> str:
    about = pick(seller.get("description") or seller.get("intro"), lang)
    if not about:  # an entry from before voice to shop
        about = seller.get("intro_ar") if lang == "ar" else seller.get("intro_en") or seller.get("intro_ar")
    return about or ""


def story_html(seller: dict, lang: str) -> str:
    """The foot of the sample shop: her picture, the shop read aloud, and her words written out (WCAG 1.2.1)."""
    said = " ".join(f'<span data-w="{i}">{esc(p[2])}</span>' for i, p in enumerate(phrases(seller, lang)))
    return (
        '<section class="story night"><img src="/shop/art/umm-hamad-shop-640.webp" srcset="/shop/art/umm-hamad-shop-640.webp 640w, '
        '/shop/art/umm-hamad-shop-1200.webp 1200w" sizes="(min-width:900px) 42vw, 100vw" width="1200" height="1200" alt="" '
        f'loading="lazy" decoding="async"><div class="st-in">{listen_html(seller, lang)}'
        f'<details class="tr" data-test="transcript"><summary>{esc(strings(lang)["words"])}{CHEVRON}</summary>'
        f'<p class="said">{said}</p></details></div></section>'
    )


def render_shop(seller: dict, sticker: str, lang: str, fixture: bool, changed: bool = False) -> str:
    """`changed`: the buyer came back from an order whose prices or products are no longer hers (server/app.py)."""
    s = strings(lang)
    standin = sticker == "000"
    about = about_text(seller, lang)
    voice = voice_html(seller, lang, standin)
    delivery = pick(seller.get("delivery"), lang)
    notes = []
    if voice and not standin and about:  # her shop has no transcript, so what she sells is said here
        notes.append((s["words_heading"], about, "description"))
    if delivery:
        notes.append((s["delivery_heading"], delivery, "delivery"))
    by_call = seller.get("order_via") == "silah_call"
    products = seller.get("products", [])
    data = {
        "sticker": sticker, "lang": lang, "cur": s["currency"], "ask": s["price_not_stated"],
        "one": by_call,  # Silah reads her one product for each order (server/orders.py)
        "segs": phrases(seller, lang) if voice else [],
        "products": [{"id": p["product_id"], "v": p["price"].get("value"), "k": order.mark(p)} for p in products],
    }
    return fill(
        template("index.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(pick(seller.get("stall_name"), lang)),
            "description": escape(about),
            "styles": head_styles(lang, "shop-v2.css"),
            "body_class": "" if voice else "bare-shop",
            "header": top_bar(lang, f"/s/{sticker}"),
            "maker": voice or bare_html(seller, lang, about, standin or is_sample(seller)),
            "order_action": f"/o/{sticker}",
            "choose": esc(s["choose"]),
            "changed": f'<p class="moved" role="alert" data-test="changed">{esc(phone_text(lang, "err_changed"))}</p>' if changed else "",
            "products": "\n".join(product_html(p, lang, i) for i, p in enumerate(products)),
            "order_button": esc(order_button(seller, lang)),
            "arrow": ARROW,
            "notes": "".join(f'<section class="deliver"><h2>{esc(h)}</h2><p data-test="{k}">{esc(text)}</p></section>'
                             for h, text, k in notes),
            "story": story_html(seller, lang) if standin and voice else "",
            "footer": footer(lang, sample=standin),
            "data": for_script(data),
        },
    )


def order_button(seller: dict, lang: str) -> str:
    """"Order on WhatsApp", or "Order" when she chose "call me through Silah" (docs/PHONE-ROUTE.md P2), and on the sample
    shop, whose order page offers both ways."""
    if seller.get("order_via") == "silah_call" or seller.get("seller_code") == demo.SELLER:
        return phone_text(lang, "order_button_call")
    return strings(lang)["order_button"]


PHONE_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6.6 10.8a15.2 15.2 0 0 0 6.6 6.6l2.2-2.2'
    'a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1'
    ' 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z" fill="currentColor"/></svg>'
)


def call_html(lang: str, call: str, items: list[tuple[dict, int]], order_code: str | None, sig: str) -> str:
    """The other way an order reaches her, on the sample shop's order page. "real" (our own laptop, server/demo.py): one tap
    makes the order that Silah then calls about. "show" (everyone else): the call, seen from both phones. "": neither."""
    if not call:
        return ""
    label = PHONE_ICON + esc(phone_text(lang, "step_call"))
    if call == "real":
        product, count = items[0]
        hidden = {"sticker": "000", "lang": lang, "p": product["product_id"], "quantity": count, "mark": order.mark(product),
                  "order_code": order_code or "", "order_sig": sig}
        act = ('<form method="post" action="/api/orders">'
               + "".join(f'<input type="hidden" name="{k}" value="{escape(str(v))}">' for k, v in hidden.items())
               + f'<button class="btn line" type="submit" data-test="call-her" data-call="real">{label}</button></form>')
        under = phone_text(lang, "st_waiting_sub")
    else:
        act = (f'<a class="btn line" data-test="call-her" data-call="show" href="/twin?lang={"ar" if lang in ("ar", "ur") else "en"}'
               f'#call">{label}</a>')
        under = phone_text(lang, "call_show")
    return (f'<div class="o-call" data-test="by-call"><h2>{esc(phone_text(lang, "no_whatsapp"))}</h2>{act}'
            f'<p class="o-small">{esc(under)}</p></div>')


def render_demo_order(seller: dict, sticker: str, lang: str, items: list[tuple[dict, int]], message_ar: str,
                      wa_href: str, order_code: str | None, sig: str = "", call: str = "show", **keep: str | None) -> str:
    """The sample shop's order: the list, the button that opens WhatsApp with no number in it (so a judge can send it
    to himself), and the Arabic message. After WhatsApp opens the page turns to night: Silah knows nothing more."""
    s = strings(lang)
    message, code_line = esc(message_ar), ""
    if order_code:
        message = message.replace(esc(order_code), f"<bdi><b>{esc(order_code)}</b></bdi>", 1)
        code_line = (f'<p class="ost-code">{esc(phone_text(lang, "st_code"))} '
                     f'<bdi data-test="order-code">{esc(order_code)}</bdi></p>')
    return fill(
        template("demo-order.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": esc(f"{s['demo_heading']} {pick(seller.get('stall_name'), lang)}"),
            "styles": head_styles(lang, "order.css"),
            "header": top_bar(lang, f"/o/{sticker}", **keep, c=order_code if sig else None, s=sig or None),
            "heading": esc(s["demo_heading"]),
            "lines": lines_html(items, lang),
            "total": total_html(items, lang),
            "wa_href": escape(wa_href),
            "open_wa": esc(s["open_wa"]),
            "arrow": ARROW,
            "sample_send": esc(s["sample_send"]),
            "call": call_html(lang, call, items, order_code, sig),
            "her_message": esc(s["her_message"]),
            "message_ar": message,
            "face": face_html(seller),
            "demo_next": esc(s["demo_next"]),
            "no_see": esc(s["no_see"]),
            "code_line": code_line,
            "code": escape(order_code or ""),
            "sig": escape(sig),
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
            "header": brand.header(),
            "text_en": esc(strings("en")[key]),
            "text_ar": esc(strings("ar")[key]),
            "footer": footer(),
        },
    )
