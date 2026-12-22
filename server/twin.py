"""The digital twin: one order, seen from both phones, step by step (home page, under the hero, and /twin).

Left (or above, on a phone): Umm Hamad's basic phone, styled as a call screen, with what is said shown as
bubbles in Arabic with English. Right (or below): her customer's smartphone: the sticker scan, her shop in
his language, the short order form a basic-phone seller's page opens, and the answer. Each step says whether it
works today or is in testing (everything that needs a call, plan/PHONE-FIRST-SELLER.md). A seller who has
WhatsApp gets the order there instead, and Silah does not call her: that route is the story further down.

Everything the customer's phone shows is the product's own output, made here at render time from the sample
shop (server/catalogue.py) and the order pages' own words (web/shop/i18n/phone.json), so the twin cannot drift from the shop.
The words live in web/shop/i18n/twin.json. web/shop/twin.js plays the steps; without it the first step shows
and every step's caption is listed in the step control. With reduced motion nothing plays by itself.
"""

from __future__ import annotations

import json
from functools import lru_cache
from html import escape

from server import brand, catalogue, shop

TWIN_LANGS = ("en", "ar")
EXAMPLE_CODE = "S00-7KQ4PM"  # an example in the real code shape; never stored
STEPS = 8
SELLER_SCREEN = {  # which screen her phone shows at each step
    "incoming": (1,),
    "call": (2, 3),
    "orders": (7,),
    "idle": (4, 5, 6),
    "done": (8,),
}
BUYER_SCREEN = {
    "lock": (1, 2, 3),
    "scan": (4,),
    "shop": (5,),
    "chat": (6, 7),
    "accepted": (8,),
}


@lru_cache(maxsize=None)
def words() -> dict:
    return json.loads((shop.SHOP / "i18n" / "twin.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def phone_words() -> dict:
    """The order form's and the buyer's order page's own words (server/phone_pages.py uses the same file)."""
    return json.loads((shop.SHOP / "i18n" / "phone.json").read_text(encoding="utf-8"))


def esc(text: str) -> str:
    return escape(text, quote=False)


def on(steps: tuple[int, ...] | list[int]) -> str:
    return " ".join(str(n) for n in steps)


PHONE_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6.6 10.8a15.2 15.2 0 0 0 6.6 6.6l2.2-2.2'
    'a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1'
    ' 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z" fill="currentColor"/></svg>'
)
CHECK = (
    '<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M4 10.5 8.2 14.5 16 5.5" fill="none" '
    'stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def seller_phone(w: dict, seller: dict) -> str:
    """Her basic phone: a candy-bar handset with a small screen and a keypad; the screen changes with the step."""
    name_ar = shop.pick(seller.get("stall_name"), "ar")
    screens = [
        f'<div class="bp-scr incoming" data-on="{on(SELLER_SCREEN["incoming"])}"><span class="bp-ring">{PHONE_ICON}</span>'
        f'<b>{esc(w["caller"])}</b><span>{esc(w["incoming"])}</span><span class="bp-soft"><i>{esc(w["answer"])}</i></span></div>',
        f'<div class="bp-scr call" data-on="{on(SELLER_SCREEN["call"])}"><span class="bp-top">{esc(w["in_call"])}</span>'
        f'<b>{esc(w["caller"])}</b><span class="bp-timer" data-timer>00:14</span>'
        f'<span class="bp-live" data-on="3">{CHECK}{esc(w["published"])}</span></div>',
        f'<div class="bp-scr call orders" data-on="{on(SELLER_SCREEN["orders"])}"><span class="bp-top">{esc(w["in_call"])}</span>'
        f'<b>{esc(w["new_orders"])}</b><span class="bp-timer">00:09</span></div>',
        f'<div class="bp-scr idle" data-on="{on(SELLER_SCREEN["idle"])}"><span class="bp-clock">10:42</span>'
        f'<span class="bp-name" lang="ar" dir="rtl">{esc(name_ar)}</span></div>',
        f'<div class="bp-scr idle done" data-on="{on(SELLER_SCREEN["done"])}"><span class="bp-clock">11:05</span>'
        f'<span class="bp-live">{CHECK}{esc(w["accepted_short"])}</span></div>',
    ]
    keys = "".join(f"<i>{k}</i>" for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"))
    return (
        '<div class="basic-phone" aria-hidden="true"><span class="bp-ear"></span>'
        f'<div class="bp-screen">{"".join(screens)}</div>'
        '<div class="bp-nav"><i class="bp-call"></i><i class="bp-pad"></i><i class="bp-end"></i></div>'
        f'<div class="bp-keys">{keys}</div></div>'
    )


def bubbles(w: dict, lang: str) -> str:
    """What is said on the calls: Arabic, with the English under it (on the English page)."""
    ar, en = words()["ar"]["say"], words()["en"]["say"]
    out = []
    for (who, step, text_ar), (_, _, text_en) in zip(ar, en):
        gloss = f'<span class="tw-gloss" lang="en" dir="ltr">{esc(text_en)}</span>' if lang != "ar" else ""
        who_name = w["caller"] if who == "silah" else w["seller_label"]
        out.append(
            f'<p class="tw-say {who}" data-on="{step}"><span class="tw-who">{esc(who_name)}</span>'
            f'<span lang="ar" dir="rtl">{esc(text_ar)}</span>{gloss}</p>'
        )
    return "".join(out)


def shop_card(seller: dict, w: dict) -> str:
    """Step 3: her shop appearing, built from her words: the name and products, the seven languages."""
    rows = "".join(
        f'<li><span>{esc(shop.product_name(p, "en"))}</span><bdi>{esc(shop.price_text(p["price"], "en"))}</bdi></li>'
        for p in seller.get("products", [])
    )
    chips = "".join(f'<i lang="{code}">{esc(shop.strings(code)["lang_name"])}</i>' for code in shop.LANGS)
    return (
        f'<div class="tw-card" data-on="3" aria-hidden="true"><b>{esc(shop.pick(seller.get("stall_name"), "en"))}</b>'
        f'<ul>{rows}</ul><p class="tw-chips">{chips}</p></div>'
    )


def buyer_shop(seller: dict, lang: str) -> str:
    """Her shop as the customer's phone shows it, in one language (the real catalogue's words)."""
    s = shop.strings(lang)
    rows = []
    for i, p in enumerate(seller.get("products", [])):
        photo = f'<img src="/{escape(p["photo"])}" alt="" width="40" height="40" loading="lazy" decoding="async">' if p.get("photo") else ""
        rows.append(
            f'<li class="{"on" if i == 0 else ""}">{photo}<span class="n">{esc(shop.product_name(p, lang))}</span>'
            f'<bdi class="p">{esc(shop.price_text(p["price"], lang))}</bdi></li>'
        )
    return (
        f'<div class="sp-shop" lang="{lang}" dir="{s["dir"]}" data-blang="{lang}">'
        f'<p class="sp-name">{esc(shop.pick(seller.get("stall_name"), lang))}</p>'
        f'<ul>{"".join(rows)}</ul><span class="sp-order">{esc(phone_words()[lang]["order_button_call"])}</span></div>'
    )


def buyer_phone(seller: dict, w: dict, all_words: dict, lang: str = "en") -> str:
    langs = all_words["buyer_langs"]
    # What the buyer's own order page says once he has sent the form, in his language.
    waiting = "".join(
        f'<p class="sp-msg" lang="{code}" dir="{shop.strings(code)["dir"]}" data-blang="{code}">'
        f'{esc(phone_words()[code]["st_waiting"])}<br>{esc(phone_words()[code]["st_code"])} '
        f'<bdi class="nowrap">{EXAMPLE_CODE}</bdi></p>'
        for code in langs
    )
    chips = "".join(
        f'<button type="button" class="sp-lang{" on" if i == 0 else ""}" data-blang-chip="{code}" lang="{code}" '
        f'aria-pressed="{"true" if i == 0 else "false"}">{esc(shop.strings(code)["lang_name"])}</button>'
        for i, code in enumerate(langs)
    )
    shops = "".join(buyer_shop(seller, code) for code in langs)
    accepted = "".join(
        f'<p class="sp-acc" lang="{code}" dir="{shop.strings(code)["dir"]}" data-blang="{code}">{esc(all_words["accepted"][code])}</p>'
        for code in langs
    )
    name_en = shop.pick(seller.get("stall_name"), lang)
    return (
        '<div class="smart-phone"><span class="sp-notch" aria-hidden="true"></span><div class="sp-screen">'
        f'<div class="sp-scr lock" data-on="{on(BUYER_SCREEN["lock"])}" aria-hidden="true"><span class="sp-clock">21:30</span>'
        '<span class="sp-date">Liwa</span></div>'
        f'<div class="sp-scr scan" data-on="{on(BUYER_SCREEN["scan"])}" aria-hidden="true">'
        '<div class="sp-view"><img src="/shop/art/sticker-360.webp" alt="" width="360" height="360" loading="lazy" decoding="async">'
        '<span class="sp-brackets"></span><span class="sp-line"></span></div>'
        f'<span class="sp-hint">{esc(w["scan_hint"])}</span></div>'
        f'<div class="sp-scr shop" data-on="{on(BUYER_SCREEN["shop"])}"><div class="sp-langs" role="group" '
        f'aria-label="{escape(w["steps"][4][1])}">{chips}</div>{shops}</div>'
        f'<div class="sp-scr chat" data-on="{on(BUYER_SCREEN["chat"])}" aria-hidden="true">'
        f'<div class="sp-chat-top"><span class="chat-avatar"></span><b>{esc(name_en)}</b></div>'
        f'<div class="sp-chat-body">{waiting}</div>'
        '<div class="sp-chat-send"><span></span><i></i></div></div>'
        f'<div class="sp-scr accepted" data-on="{on(BUYER_SCREEN["accepted"])}" aria-hidden="true">'
        f'<span class="sp-ok">{CHECK}</span><b>{esc(name_en)}</b>{accepted}</div>'
        "</div></div>"
    )


def render_twin(lang: str = "en", heading_level: int = 2) -> str:
    """The twin section, ready HTML, in English or Arabic."""
    lang = lang if lang in TWIN_LANGS else "en"
    all_words = words()
    w = all_words[lang]
    seller = catalogue.standin_seller()
    steps = []
    for i, (title, sub, state) in enumerate(w["steps"], 1):
        steps.append(
            f'<li><button type="button" class="tw-step {state}" data-go="{i}" aria-current="{"step" if i == 1 else "false"}">'
            f'<span class="tw-dot" aria-hidden="true">{i}</span><span class="tw-step-t">{esc(title)}</span>'
            f'<span class="tw-tag {state}">{esc(w[state])}</span></button></li>'
        )
    captions = "".join(
        f'<div class="tw-cap" data-on="{i}"><p class="tw-cap-t display">{esc(title)}</p>'
        f'<p class="tw-cap-s"><span class="tw-tag {state}">{esc(w[state])}</span> {esc(sub)}</p></div>'
        for i, (title, sub, state) in enumerate(w["steps"], 1)
    )
    h = f"h{heading_level}"
    play = (
        f'<button type="button" class="tw-play" data-play aria-pressed="false" data-play-label="{escape(w["play"])}" '
        f'data-pause-label="{escape(w["pause"])}"><svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">'
        '<path class="i-play" d="M6 4.2v11.6L15.5 10z"/><path class="i-pause" d="M5.5 4h3v12h-3zM11.5 4h3v12h-3z"/></svg>'
        f'<span>{esc(w["play"])}</span></button>'
    )
    arrow = '<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M12.5 4 6.5 10l6 6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return (
        f'<section class="twin" id="twin" data-twin data-step="1" data-test="twin" lang="{lang}" '
        f'dir="{"rtl" if lang == "ar" else "ltr"}" aria-labelledby="twin-h">'
        '<div class="twin-in">'
        f'<header class="twin-head"><{h} class="display twin-h" id="twin-h">{esc(w["title"])}</{h}>'
        f'<p class="twin-sub">{esc(w["sub"])}</p></header>'
        f'<div class="tw-caps" aria-live="polite">{captions}</div>'
        '<div class="twin-stage">'
        f'<figure class="tw-side seller"><figcaption><b>{esc(w["seller_label"])}</b><span>{esc(w["seller_kind"])}</span></figcaption>'
        f'<div class="tw-says">{bubbles(w, lang)}{shop_card(seller, w)}</div>{seller_phone(w, seller)}</figure>'
        '<div class="tw-tie" aria-hidden="true"><svg viewBox="0 0 120 40" focusable="false"><path class="tw-thread" '
        'd="M2 22C22 8 40 34 58 20c6-5 10-10 4-12s-8 8-2 12c14 9 34-12 56 2"/><circle class="tw-knot" cx="60" cy="16" r="3.4"/>'
        f'</svg><p class="tw-tally" data-on="6 7 8">{esc(w["tally"])}</p></div>'
        f'<figure class="tw-side buyer"><figcaption><b>{esc(w["buyer_label"])}</b><span>{esc(w["buyer_kind"])}</span></figcaption>'
        f"{buyer_phone(seller, w, all_words, lang)}</figure>"
        "</div>"
        '<nav class="tw-ctl" aria-label="' + escape(w["steps_label"]) + '">'
        f'<button type="button" class="tw-arrow prev" data-prev aria-label="{escape(w["prev"])}">{arrow}</button>'
        f"{play}"
        f'<button type="button" class="tw-arrow next" data-next aria-label="{escape(w["next"])}">{arrow}</button>'
        '<span class="tw-progress" aria-hidden="true"><i></i></span>'
        f'<ol class="tw-steps">{"".join(steps)}</ol></nav>'
        "</div></section>"
    )


def render_page(lang: str | None = None) -> str:
    """/twin: the twin on its own page, with the shared header and the one footer line."""
    lang = lang if lang in TWIN_LANGS else "en"
    w = words()[lang]
    other = "ar" if lang == "en" else "en"
    switch = (
        f'<a class="bar-link" href="/twin?lang={other}" lang="{other}" hreflang="{other}" data-test="lang-switch">'
        f'{esc("العربية" if other == "ar" else "English")}</a>'
    )
    cta_text = w["cta"]
    cta = f'<a class="button" href="/s/000?lang={lang}">{esc(cta_text)}</a>'
    direction = "rtl" if lang == "ar" else "ltr"
    return shop.fill(
        shop.template("twin.html"),
        {
            "lang": lang,
            "dir": direction,
            "title": esc(w["page_title"]),
            "description": escape(w["sub"]),
            "styles": brand.styles(direction),
            "header": brand.header(f"/?lang={lang}", switch + cta),
            "twin": render_twin(lang, heading_level=1),
            "footer": shop.footer(lang),
        },
    )
