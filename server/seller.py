"""The seller's private page, /seller/<token>: every Silah message to her, and three buttons to say what happened.

A tap makes an order code and sends the visitor to the seller's WhatsApp with the code in the message. Only the
seller can tell whether that message reached her, whether she answered, and whether it became a sale. Her
three buttons write a confirm event (docs/CONTRACT.md section 5); the funnel counts an enquiry only when she
confirmed it and an order only when she marked it sold (docs/RULES.md: a tap is never an order).

The page is reached only by the 32-character token in the private registry. It never shows a visitor id or
anything about the visitor: the order code, the product, the time and her own answer. Arabic first, with a
small English gloss for judges; the Arabic is machine translated until a native speaker checks it.
"""

from __future__ import annotations

from datetime import datetime
from html import escape

from server import brand, catalogue, shop

CONFIRMS = ("received", "answered", "sold")
WORDS = {
    "title": ("رسائل من صِلة", "Messages from Silah"),
    "job": ("كل رسالة فيها رمز من صِلة. اضغط ما حصل لها.", "Each message carries a Silah code. Press what happened to it."),
    "received": ("وصلت", "Reached me"),
    "answered": ("تم الرد", "I replied"),
    "sold": ("تم البيع", "Sold"),
    "none": ("لا رسائل بعد. أول من يضغط «اطلب» من ملصقك تظهر رسالته هنا.",
             "No messages yet. The first visitor who presses Order on your sticker appears here."),
    "scans": ("فتحوا صفحتك", "opened your page"),
    "taps": ("ضغطوا «اطلب»", "pressed Order"),
    "enquiries": ("وصلتك", "reached you"),
    "orders": ("بيع", "sold"),
    "saved": ("تم الحفظ", "Saved"),
    "about_title": ("عن هذه الصفحة", "About this page"),
    "private": ("هذه صفحتك وحدك. لا ترسل رابطها لأحد.", "This page is yours alone. Do not share its link."),
    "no_visitor": ("لا نرى رقم الزائر ولا اسمه: فقط الرمز والمنتج والوقت.",
                   "We never see the visitor's number or name: only the code, the product and the time."),
    "form_kept": ("تحفظ صِلة اسم المشتري ورقمه لترتيب الطلب. ولا نعرضهما هنا.",
                  "Silah keeps the buyer's name and number to arrange the order. We do not show them here."),
    "mt": ("النص العربي ترجمة آلية، لم يراجعه متحدث أصلي بعد.",
           "The Arabic is machine translated, not yet checked by a native speaker."),
    "connects": ("صِلة توصلك بالزائر. لا تبيع ولا توصل ولا تستلم أي مبلغ.",
                 "Silah connects you with the visitor. It does not sell, deliver or take payment."),
}


def ar(key: str) -> str:
    return WORDS[key][0]


def en(key: str) -> str:
    return WORDS[key][1]


def enquiries(code: str, events: list[dict]) -> list[dict]:
    """Her taps, newest first, each with the latest confirm she gave (or None). Team-device taps are left out."""
    taps: dict[str, dict] = {}
    status: dict[str, str] = {}
    for e in events:
        if e.get("seller_code") != code or e.get("team_device"):
            continue
        if e["type"] == "tap" and e.get("order_code"):
            taps.setdefault(e["order_code"], e)
        elif e["type"] == "confirm" and e.get("order_code"):
            status[e["order_code"]] = e["confirm"]  # events arrive oldest first: the last one wins
    rows = [dict(tap, status=status.get(oc)) for oc, tap in taps.items()]
    return sorted(rows, key=lambda r: r["ts"], reverse=True)


def counts(code: str, events: list[dict], rows: list[dict]) -> dict[str, int]:
    scans = {e.get("visitor") or e["event_id"] for e in events
             if e.get("seller_code") == code and e["type"] == "scan" and not e.get("team_device")}
    return {
        "scans": len(scans),
        "taps": len(rows),
        "enquiries": sum(1 for r in rows if r["status"]),
        "orders": sum(1 for r in rows if r["status"] == "sold"),
    }


def when(ts: str) -> str:
    t = datetime.fromisoformat(ts)
    return f"{t:%d/%m} {t:%H:%M}"


def product_label(seller: dict | None, product_id: str | None) -> tuple[str, str]:
    for p in (seller or {}).get("products", []):
        if p.get("product_id") == product_id:
            return shop.product_name(p, "ar"), shop.product_name(p, "en")
    return product_id or "", product_id or ""


def row_html(token: str, seller: dict | None, row: dict) -> str:
    name_ar, name_en = product_label(seller, row.get("product_id"))
    buttons = "".join(
        f'<button type="submit" name="confirm" value="{c}" class="confirm-button" data-test="confirm-{c}"'
        f' aria-pressed="{"true" if row["status"] == c else "false"}">'
        f'<span lang="ar">{escape(ar(c))}</span><small lang="en" dir="ltr">{escape(en(c))}</small></button>'
        for c in CONFIRMS
    )
    return (
        f'<li class="enquiry" data-test="enquiry" data-status="{escape(row["status"] or "")}">'
        f'<form method="post" action="/seller/{escape(token)}/confirm">'
        f'<input type="hidden" name="order_code" value="{escape(row["order_code"])}">'
        f'<p class="enquiry-head"><bdi class="code" dir="ltr">{escape(row["order_code"])}</bdi>'
        f'<span class="enquiry-when" dir="ltr">{escape(when(row["ts"]))}</span></p>'
        f'<p class="enquiry-product"><span lang="ar">{escape(name_ar)}</span>'
        f'<small lang="en" dir="ltr">{escape(name_en)}</small></p>'
        f'<div class="confirm-buttons">{buttons}</div></form></li>'
    )


def render(token: str, code: str, events: list[dict], saved: str | None = None) -> str:
    seller = catalogue.seller(code)
    rows = enquiries(code, events)
    c = counts(code, events, rows)
    stall = shop.pick((seller or {}).get("stall_name"), "ar") or code
    tally = "".join(
        f'<li><b class="num">{c[k]}</b><span lang="ar">{escape(ar(k))}</span>'
        f'<small lang="en" dir="ltr">{escape(en(k))}</small></li>'
        for k in ("scans", "taps", "enquiries", "orders")
    )
    listing = (
        f'<ul class="list enquiries" data-test="enquiries">{"".join(row_html(token, seller, r) for r in rows)}</ul>'
        if rows
        else f'<p class="none" data-test="no-enquiries">{escape(ar("none"))}<small lang="en" dir="ltr">{escape(en("none"))}</small></p>'
    )
    flash = (
        f'<p class="saved" role="status" data-test="saved">{escape(ar("saved"))} <bdi dir="ltr">{escape(saved)}</bdi></p>'
        if saved else ""
    )
    # Her buyers leave a name and a number only on a "call me through Silah" shop: the page must not deny it.
    kept = "form_kept" if (seller or {}).get("order_via") == "silah_call" else "no_visitor"
    about = brand.about(
        ar("about_title"),
        [f'{escape(ar(k))}<span class="gloss-line" lang="en" dir="ltr">{escape(en(k))}</span>'
         for k in ("private", kept, "mt", "connects")],
        "ar",
        "rtl",
    )
    return shop.fill(
        shop.template("seller.html"),
        {
            "title": escape(f"{ar('title')}: {stall}"),
            "styles": brand.styles("rtl"),
            "header": brand.header("/?lang=ar"),
            "heading": escape(ar("title")),
            "heading_en": escape(en("title")),
            "stall": escape(stall),
            "job": escape(ar("job")),
            "job_en": escape(en("job")),
            "tally": tally,
            "flash": flash,
            "listing": listing,
            "about": about,
            "footer": shop.footer("ar"),
        },
    )
