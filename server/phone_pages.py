"""The phone-first pages (docs/PHONE-ROUTE.md P2, P4, P5), in the shop's seven languages:

- the order form, on a shop whose seller chose "call me through Silah" (no WhatsApp anywhere);
- the buyer's order page /o/<code>: night while Silah waits for her, day once she has said yes, and one thread of
  steps: sent, Silah calls her, her answer, then picked up and handed over if a runner carries it;
- the Silah Runner's page /r/<token>: today's pickups, each with "Picked up" then "Handed over".

The form and the order page use web/shop/order.html and order.css (docs/DESIGN.md); the runner's page and the plain
"no order" page keep web/shop/phone.html and phone.css. Strings are web/shop/i18n/phone.json. Every value is escaped. No page shows a buyer's details except the runner's page, and
there only for the orders that runner carries, so the runner can call the buyer at the handover.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from html import escape

from server import brand, order, orders, shop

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


def order_page(lang: str, title: str, body: str, *, refresh: int | None = None, path: str, sample: bool,
               night: bool = False, **keep: str | None) -> str:
    """The shell of the form and the buyer's order page. `keep` travels in every language link (server/shop.py)."""
    foot = shop.footer(lang, sample=sample)
    return shop.fill(
        shop.template("order.html"),
        {
            "lang": lang,
            "dir": shop.strings(lang)["dir"],
            "title": e(title),
            # Only for a browser without scripts: order.js asks quietly and opens the page again only when something changed.
            "refresh": f'<noscript><meta http-equiv="refresh" content="{int(refresh)}"></noscript>' if refresh else "",
            "styles": shop.head_styles(lang, "order.css"),
            "header": shop.top_bar(lang, path, **keep),
            "body": body,
            "footer": foot.replace('class="foot"', 'class="foot night"', 1) if night else foot,
        },
    )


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


# ---------- P2: the order form ----------

def render_form(seller: dict, sticker: str, product: dict, quantity: int, code: str | None, lang: str,
                error: str | None = None, values: dict | None = None, sig: str = "") -> str:
    """Her name, number and town, for what the buyer already chose on the shop. A mistake is said under its own field;
    a refusal that belongs to no field (her list is full, try again) is said above the form."""
    values = values or {}
    shop_name = shop.pick(seller.get("stall_name"), lang)
    title = t(lang, "form_title", shop=shop_name)
    product_id = product["product_id"]
    keep = {"i": f"{product_id}:{quantity}", "k": order.mark(product), "c": code if sig else None, "s": sig or None}
    here = shop.address(f"/o/{sticker}", **keep, lang=lang)  # this very form again, with its order code (order.js)

    def field(key: str, label: str, control: str) -> str:
        """`control` is the input with a %s where its state goes."""
        wrong = error == key
        state = f'aria-describedby="{key}-err"' + (' aria-invalid="true"' if wrong else "")
        note = f'<p class="err" id="{key}-err" data-test="err-{key}"{"" if wrong else " hidden"}>{e(t(lang, "err_" + key))}</p>'
        return f'<div class="fld">{label}{control.replace("%s", state, 1)}{note}</div>'

    towns = "".join(
        f'<option value="{town}"{" selected" if values.get("deliver_to") == town else ""}>{e(t(lang, "town_" + town))}</option>'
        for town in orders.TOWNS
    )
    stop = "" if error in (None, "name", "phone", "consent") else (
        f'<p class="o-stop" role="alert" data-test="form-error">{e(t(lang, "err_" + error))}</p>')
    ticked = " checked" if values.get("consent") else ""
    body = (
        f'<main class="ofo"><section class="o-head"><h1>{e(title)}</h1><p class="o-how">{e(t(lang, "st_waiting_sub"))}</p>'
        f'{shop.lines_html([(product, quantity)], lang)}</section>{stop}'
        '<form class="o-form stitch-top" method="post" action="/api/orders" novalidate data-form '
        f'data-at="{e(here)}" data-test="order-request-form">'
        f'<input type="hidden" name="order_code" value="{e(code or "")}">'
        f'<input type="hidden" name="order_sig" value="{e(sig)}">'
        f'<input type="hidden" name="mark" value="{order.mark(product)}">'
        f'<input type="hidden" name="sticker" value="{e(sticker)}">'
        f'<input type="hidden" name="lang" value="{e(lang)}">'
        f'<input type="hidden" name="p" value="{e(product_id)}"><input type="hidden" name="quantity" value="{int(quantity)}">'
        + field("name", f'<label for="name">{e(t(lang, "form_name"))}</label>',
                f'<input id="name" name="name" autocomplete="name" maxlength="40" required %s value="{e(values.get("name", ""))}">')
        + field("phone", f'<label for="phone">{e(t(lang, "form_phone"))}</label>',
                '<input id="phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" dir="ltr" maxlength="20" '
                f'required %s value="{e(values.get("phone", ""))}">')
        + f'<div class="fld"><label for="town">{e(t(lang, "form_town"))}</label><select id="town" name="deliver_to">{towns}</select></div>'
        + field("consent", "", f'<label class="tick"><input type="checkbox" id="consent" name="consent" value="yes" required %s{ticked}>'
                               f'<span>{e(t(lang, "form_consent"))}</span></label>')
        + f'<button class="btn" type="submit" data-test="send-request">{e(t(lang, "form_send"))}</button></form>'
        f'<p class="o-back"><a class="link" href="/s/{e(sticker)}?lang={e(lang)}">{e(shop.strings(lang)["back"])}</a></p></main>'
    )
    return order_page(lang, title, body, path=f"/o/{sticker}", sample=shop.is_sample(seller), **keep)


# ---------- P2 and P4: the buyer's order page ----------

def _knot(state: str, label: str, when: str = "", test: str = "") -> str:
    """One step on the thread: done, now (it swings) or next (hollow)."""
    now = ' aria-current="step"' if state == "now" else ""
    return (f'<li class="{state}" data-test="{test}" data-state="{state}"{now}><span>{e(label)}</span>'
            + (f"<time>{e(when)}</time>" if when else "") + "</li>")


def _hhmm(iso: str | None) -> str:
    return iso[11:16] if iso else ""


def _when(iso: str | None) -> str:
    """The time, with the day before it unless it is today in the UAE (24/12 10:00), so an old step is not read as today."""
    if not iso:
        return ""
    today = orders.clock().astimezone(orders.UAE).date().isoformat()
    return iso[11:16] if iso[:10] == today else f"{iso[8:10]}/{iso[5:7]} {iso[11:16]}"


def render_status(record: dict, seller: dict | None, lang: str, called_at: str | None = None) -> str:
    """`called_at`: when Silah last called her about this order (server/calls.py). Without it the call has no time."""
    stage = orders.stage(record)
    status = record["status"]
    asked, taken = record["quantity"], record.get("quantity_accepted")
    fewer = status == "changed" and taken is not None
    yes = status in ("accepted", "changed")
    big = ""
    if stage == "waiting":
        head, sub = t(lang, "st_waiting"), t(lang, "st_waiting_sub")
    elif stage == "expired":
        head, sub = t(lang, "st_expired"), t(lang, "st_expired_sub")
    elif stage == "declined":
        head, sub = t(lang, "st_declined"), t(lang, "st_declined_sub")
    elif stage == "handed_over":
        head, sub = t(lang, "st_handed_over"), ""
    elif stage == "picked_up":
        head, sub = t(lang, "st_picked_up"), ""
    else:
        head = t(lang, "st_changed", n=taken, m=asked) if fewer else t(lang, "st_accepted")
        sub = t(lang, "st_runner") if record.get("runner") else t(lang, "st_contact")
        big = (f'<p class="ost-big n" aria-hidden="true" data-test="big"><s>{asked}</s>{taken}</p>' if fewer
               else '<p class="ost-big" lang="ar" dir="rtl" aria-hidden="true" data-test="big">نعم</p>')

    answered = status in orders.ANSWERS
    knots = [
        _knot("done", t(lang, "step_sent"), _when(record["created_at"]), "step-sent"),
        _knot("done" if answered or called_at else "now", t(lang, "step_call"), _when(called_at), "step-call"),
        _knot("done" if answered else ("now" if called_at else "next"), t(lang, "step_answer"),
              _when(record.get("answered_at")), "step-answer"),
    ]
    if stage == "expired":  # nothing more will happen: no empty steps that look as if they are still to come
        knots = knots[:1]
    picked, handed = record.get("picked_up_at"), record.get("handed_over_at")
    if yes and (record.get("runner") or picked):
        knots.append(_knot("done" if picked else "next", t(lang, "step_picked_up"), _when(picked), "step-picked-up"))
        knots.append(_knot("done" if handed else "next", t(lang, "step_handed_over"), _when(handed), "step-handed-over"))

    names, units = record.get("product_names"), record.get("unit_label")
    line = shop.line_html(shop.pick(names, lang) or record["product_id"], shop.pick(units, lang), record.get("price_value"),
                          taken if fewer else asked, lang, asked=asked if fewer else None)
    final = stage in ("declined", "handed_over", "expired")
    back = (f'<p><a class="link" href="/s/{e(record["sticker"])}?lang={e(lang)}">{e(shop.strings(lang)["back"])}</a></p>'
            if record.get("sticker") else "")
    body = (
        f'<main class="ost night{" is-yes" if yes else ""}" data-ost data-test="order-status" data-stage="{stage}" '
        f'data-code="{e(record["order_code"])}"><div class="wash" aria-hidden="true"></div><div class="ost-in">'
        f'<div class="ost-her"><svg class="ost-th" aria-hidden="true"></svg><span class="face">{shop.face_html(seller)}</span>'
        f'<span class="ost-sil" aria-hidden="true">{shop.dates_svg()}</span></div>{big}'
        f'<h1 data-test="status-heading">{e(head)}</h1>' + (f'<p class="ost-sub">{e(sub)}</p>' if sub else "")
        + f'<ul class="o-lines" data-test="order-line">{line}</ul>'
        f'<ol class="knots" aria-label="{e(t(lang, "st_title"))}">{"".join(knots)}</ol>'
        f'<p class="ost-code">{e(t(lang, "st_code"))} <bdi data-test="order-code">{e(record["order_code"])}</bdi></p>'
        + ("" if final else f'<p class="ost-live">{e(t(lang, "st_live"))} {e(t(lang, "st_close"))}</p>')
        + f"{back}</div></main>"
    )
    version = hashlib.sha256(body.encode()).hexdigest()[:12]  # order.js asks again and compares this alone
    body = body.replace(" data-ost ", f' data-ost data-v="{version}"{"" if final else " data-live"} ', 1)
    return order_page(lang, t(lang, "st_title"), body, refresh=None if final else 30, path=f"/o/{record['order_code']}",
                      sample=bool(record.get("fixture")), night=True)


def render_status_missing(lang: str) -> str:
    body = f'<section class="ph-status"><h1 class="ph-title">{e(t(lang, "st_none"))}</h1></section>'
    return page(lang, t(lang, "st_title"), body)


# ---------- P5: the Silah Runner's page ----------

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
