"""The phone-first pages (plan/PHONE-FIRST-SELLER.md WP-P2, WP-P4, WP-P5), in the shop's seven languages:

- the order form, on a shop whose seller chose "call me through Silah" (no WhatsApp anywhere);
- the buyer's order page /o/<code>: one thread with four knots, sent, her answer, picked up, handed over;
- the Silah Runner's page /r/<token>: today's pickups, each with "Picked up" then "Handed over".

The page shell is web/shop/phone.html; strings are web/shop/i18n/phone.json; styles web/shop/phone.css read
only the brand tokens. Every value is escaped. No page shows a buyer's details except the runner's page, and
there only for the orders that runner carries, so the runner can call the buyer at the handover.
"""

from __future__ import annotations

import json
from functools import lru_cache
from html import escape

from server import brand, orders, shop

LANGS = shop.LANGS


@lru_cache(maxsize=None)
def _all() -> dict:
    return json.loads((shop.SHOP / "i18n" / "phone.json").read_text(encoding="utf-8"))


def t(lang: str, key: str, **slots) -> str:
    text = _all().get(lang, {}).get(key) or _all()["en"][key]
    for k, v in slots.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def e(text) -> str:
    return escape(str(text), quote=True)


def page(lang: str, title: str, body: str, *, refresh: int | None = None, path: str = "", sample: bool = False) -> str:
    s = shop.strings(lang)
    return shop.fill(
        shop.template("phone.html"),
        {
            "lang": lang,
            "dir": s["dir"],
            "title": e(title),
            "refresh": f'<meta http-equiv="refresh" content="{int(refresh)}">' if refresh else "",
            "styles": brand.styles(s["dir"]),
            "header": brand.header(f"/?lang={'ar' if lang in ('ar', 'ur') else 'en'}"),
            "lang_links": shop.lang_links(path, lang) if path else "",
            "body": body,
            "footer": shop.footer(lang, sample=sample),
        },
    )


# ---------- WP-P2: the order form ----------

def render_form(seller: dict, sticker: str, product_id: str, code: str | None, lang: str,
                error: str | None = None, values: dict | None = None) -> str:
    values = values or {}
    shop_name = shop.pick(seller.get("stall_name"), lang)
    chosen = values.get("p") or product_id
    rows = []
    for p in seller.get("products", []):
        checked = " checked" if p["product_id"] == chosen else ""
        rows.append(
            '<label class="ph-pick">'
            f'<input type="radio" name="p" value="{e(p["product_id"])}"{checked} required>'
            f'<span class="ph-pick-name">{e(shop.product_name(p, lang))}</span>'
            f'<span class="ph-pick-unit">{e(shop.product_unit(p, lang))}</span>'
            f'{shop.price_span(p["price"], lang)}</label>'
        )
    towns = "".join(
        f'<option value="{town}"{" selected" if values.get("deliver_to") == town else ""}>{e(t(lang, "town_" + town))}</option>'
        for town in orders.TOWNS
    )
    qty = values.get("quantity") or "1"
    err = f'<p class="ph-error" role="alert" data-test="form-error">{e(t(lang, "err_" + error))}</p>' if error else ""
    body = (
        f'<section class="ph-head"><h1 class="ph-title">{e(t(lang, "form_title", shop=shop_name))}</h1>'
        f'<p class="ph-sub">{e(t(lang, "form_sub"))}</p></section>'
        f'{err}'
        '<form class="ph-form" method="post" action="/api/orders" data-test="order-request-form">'
        f'<input type="hidden" name="order_code" value="{e(code or "")}">'
        f'<input type="hidden" name="sticker" value="{e(sticker)}">'
        f'<input type="hidden" name="lang" value="{e(lang)}">'
        f'<fieldset class="ph-set"><legend>{e(t(lang, "form_product"))}</legend>{"".join(rows)}</fieldset>'
        f'<div class="ph-field ph-qty"><label for="qty">{e(t(lang, "form_quantity"))}</label>'
        '<div class="ph-stepper">'
        f'<button type="button" class="ph-step" data-step="-1" aria-label="{e(t(lang, "form_less"))}">−</button>'
        f'<input id="qty" name="quantity" type="number" inputmode="numeric" min="1" max="{orders.MAX_QUANTITY}" value="{e(qty)}" required>'
        f'<button type="button" class="ph-step" data-step="1" aria-label="{e(t(lang, "form_more"))}">+</button></div></div>'
        f'<div class="ph-field"><label for="name">{e(t(lang, "form_name"))}</label>'
        f'<input id="name" name="name" autocomplete="name" maxlength="40" required value="{e(values.get("name", ""))}"></div>'
        f'<div class="ph-field"><label for="phone">{e(t(lang, "form_phone"))}</label>'
        f'<input id="phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" dir="ltr" maxlength="20" required value="{e(values.get("phone", ""))}"></div>'
        f'<div class="ph-field"><label for="town">{e(t(lang, "form_town"))}</label>'
        f'<select id="town" name="deliver_to" required>{towns}</select></div>'
        f'<label class="ph-consent"><input type="checkbox" name="consent" value="yes" required> <span>{e(t(lang, "form_consent"))}</span></label>'
        f'<button type="submit" class="order-button" data-test="send-request">{e(t(lang, "form_send"))}</button>'
        f'<p class="ph-note">{e(t(lang, "form_pay"))}</p>'
        '</form>'
        f'<p><a class="back" href="/s/{e(sticker)}?lang={e(lang)}">{e(shop.strings(lang)["back"])}</a></p>'
        "<script>document.querySelectorAll('.ph-step').forEach(function(b){b.addEventListener('click',function(){"
        "var q=document.getElementById('qty');var v=Math.min(20,Math.max(1,(parseInt(q.value,10)||1)+parseInt(b.dataset.step,10)));"
        "q.value=v;})});</script>"
    )
    return page(lang, t(lang, "form_title", shop=shop_name), body)


# ---------- WP-P2 and WP-P4: the buyer's order page ----------

def _knot(state: str, label: str, when: str = "", test: str = "") -> str:
    """One knot on the thread: done (filled), now (the accent, pulsing once), next (hollow), or no (crossed)."""
    return (
        f'<li class="knot {state}" data-test="{test}" data-state="{state}">'
        '<span class="knot-dot" aria-hidden="true"></span>'
        f'<span class="knot-label">{e(label)}</span>'
        + (f'<span class="knot-when"><bdi>{e(when)}</bdi></span>' if when else "")
        + "</li>"
    )


def _hhmm(iso: str | None) -> str:
    return iso[11:16] if iso else ""


def render_status(record: dict, seller: dict | None, lang: str) -> str:
    stage = orders.stage(record)
    s = shop.strings(lang)
    names = record.get("product_names") or {}
    product = names.get(lang) or names.get("en") or names.get("ar") or record["product_id"]
    unit = (record.get("unit_label") or {}).get(lang) or (record.get("unit_label") or {}).get("en") or ""
    shop_name = shop.pick((seller or {}).get("stall_name"), lang)
    quantity = record.get("quantity_accepted") or record["quantity"]
    status = record["status"]

    if stage == "waiting":
        head, sub = t(lang, "st_waiting"), t(lang, "st_waiting_sub")
    elif stage == "declined":
        head, sub = t(lang, "st_declined"), t(lang, "st_declined_sub")
    elif stage == "handed_over":
        head, sub = t(lang, "st_handed_over"), ""
    elif stage == "picked_up":
        head, sub = t(lang, "st_picked_up"), ""
    else:
        head = t(lang, "st_changed", n=record["quantity_accepted"], m=record["quantity"]) if status == "changed" else t(lang, "st_accepted")
        sub = t(lang, "st_runner") if record.get("runner") else t(lang, "st_contact")

    answered = status in ("accepted", "changed", "declined")
    knots = [_knot("done", t(lang, "step_sent"), _hhmm(record["created_at"]), "step-sent")]
    if status == "declined":
        knots.append(_knot("no", t(lang, "st_declined"), _hhmm(record.get("answered_at")), "step-answer"))
    else:
        answer_label = t(lang, "st_accepted") if answered else t(lang, "step_answer")
        knots.append(_knot("done" if answered else "now", answer_label, _hhmm(record.get("answered_at")), "step-answer"))
        picked, handed = record.get("picked_up_at"), record.get("handed_over_at")
        if record.get("runner") or picked:
            knots.append(_knot("done" if picked else ("now" if answered else "next"), t(lang, "step_picked_up"), _hhmm(picked), "step-picked-up"))
            knots.append(_knot("done" if handed else ("now" if picked else "next"), t(lang, "step_handed_over"), _hhmm(handed), "step-handed-over"))
    final = stage in ("declined", "handed_over")
    line = f"{quantity} × {product}" + (f" · {unit}" if unit else "")
    body = (
        f'<section class="ph-status" data-test="order-status" data-stage="{stage}">'
        f'<p class="ph-shop">{e(shop_name)}</p>'
        f'<h1 class="ph-title" data-test="status-heading">{e(head)}</h1>'
        + (f'<p class="ph-sub">{e(sub)}</p>' if sub else "")
        + f'<p class="ph-line" data-test="order-line"><bdi>{e(line)}</bdi></p>'
        f'<ol class="knots" aria-label="{e(t(lang, "st_title"))}">{"".join(knots)}</ol>'
        f'<p class="ph-code"><span>{e(t(lang, "st_code"))}</span> <bdi class="code" data-test="order-code">{e(record["order_code"])}</bdi></p>'
        + ("" if final else f'<p class="ph-note">{e(t(lang, "st_live"))}</p>')
        + f'<p class="ph-note">{e(s["connects"])}</p>'
        + (f'<p><a class="back" href="/s/{e(record["sticker"])}?lang={e(lang)}">{e(s["back"])}</a></p>' if record.get("sticker") else "")
        + "</section>"
    )
    return page(lang, t(lang, "st_title"), body, refresh=None if final else 30, path=f"/o/{record['order_code']}",
                sample=bool(record.get("fixture")))


def render_status_missing(lang: str) -> str:
    body = f'<section class="ph-status"><h1 class="ph-title">{e(t(lang, "st_none"))}</h1></section>'
    return page(lang, t(lang, "st_title"), body)


# ---------- WP-P5: the Silah Runner's page ----------

def render_runner(token: str, runner: str, records: list[dict], sellers: dict[str, dict], buyers: dict[str, dict],
                  lang: str) -> str:
    open_ones = [r for r in records if r["status"] in ("accepted", "changed") and not r.get("handed_over_at")]
    done = [r for r in records if r.get("handed_over_at")]
    rows = []
    for r in open_ones:
        seller = sellers.get(r["seller_code"]) or {}
        market = seller.get("market") or {}
        place = market.get("name_ar") if lang == "ar" else market.get("name_en") or market.get("name_ar") or ""
        names = r.get("product_names") or {}
        product = names.get(lang) or names.get("en") or names.get("ar") or r["product_id"]
        qty = r.get("quantity_accepted") or r["quantity"]
        buyer = buyers.get(r["order_code"]) or {}
        call = (f'<a class="ph-call" href="tel:{e(buyer["phone"])}" data-test="call-buyer">{e(t(lang, "r_call"))}</a> '
                f'<span class="ph-buyer"><bdi>{e(buyer.get("name", ""))}</bdi></span>') if buyer.get("phone") else ""
        step = "handed_over" if r.get("picked_up_at") else "picked_up"
        rows.append(
            f'<li class="pickup" data-test="pickup" data-code="{e(r["order_code"])}">'
            f'<p class="pickup-code"><bdi class="code">{e(r["order_code"])}</bdi></p>'
            f'<p class="pickup-what"><bdi>{e(qty)} × {e(product)}</bdi></p>'
            '<dl class="pickup-where">'
            f'<dt>{e(t(lang, "r_from"))}</dt><dd>{e(shop.pick(seller.get("stall_name"), lang))}'
            + (f' · {e(place)}' if place and place not in shop.pick(seller.get("stall_name"), lang) else "") + "</dd>"
            + (f'<dt>{e(t(lang, "r_when"))}</dt><dd>{e(r["pickup_note"])}</dd>' if r.get("pickup_note") else "")
            + f'<dt>{e(t(lang, "r_to"))}</dt><dd>{e(t(lang, "town_" + r["deliver_to"]))}</dd></dl>'
            f'{call}'
            f'<form method="post" action="/r/{e(token)}/step"><input type="hidden" name="order_code" value="{e(r["order_code"])}">'
            f'<input type="hidden" name="step" value="{step}"><input type="hidden" name="lang" value="{e(lang)}">'
            + (f'<p class="pickup-done">✓ {e(t(lang, "r_picked_up"))} <bdi>{e(_hhmm(r["picked_up_at"]))}</bdi></p>' if r.get("picked_up_at") else "")
            + f'<button type="submit" class="order-button" data-test="{step.replace("_", "-")}">{e(t(lang, "r_" + step))}</button>'
            "</form></li>"
        )
    listing = (f'<ol class="pickups">{"".join(rows)}</ol>' if rows
               else f'<p class="ph-sub" data-test="no-pickups">{e(t(lang, "r_none"))}</p>')
    body = (
        '<section class="ph-runner" data-test="runner">'
        f'<p class="ph-shop">{e(t(lang, "r_title"))} <bdi>{e(runner)}</bdi></p>'
        f'<h1 class="ph-title">{e(t(lang, "r_heading"))}</h1>'
        f'{listing}'
        f'<p class="ph-count" data-test="runner-count">{e(t(lang, "r_count", n=len(done)))}</p>'
        f'<p class="ph-note">{e(t(lang, "r_fee"))}</p>'
        "</section>"
    )
    return page(lang, t(lang, "r_title"), body, path=f"/r/{token}")
