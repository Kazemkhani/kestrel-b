"""The /ship-quote page: a plain GET form and one row per carrier.

Works without JavaScript and makes no request to another address. Every
price says "test price". Arabic sits beside English; it is a machine
translation, labelled as such. It wears the Silah brand (the shared header,
styles and "About this prototype" panel from server/brand.py).
"""

from __future__ import annotations

import html

from shipping.cache import TTL_SECONDS
from shipping.models import FIXTURE, NOT_AVAILABLE, OK, TIMEOUT, Quote
from shipping.places import BUYER_CITIES, MAX_KG, MIN_KG, SELLER_TOWNS, Parcel
from shipping.quote import TIMEOUT_SECONDS

BAND = "STAND-IN DATA, NOT A RESULT"
FOOTER_EN = "Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor."
FOOTER_AR = "نموذج طلابي لهاكاثون تطوير، النسخة الثانية. ليس خدمة لأي جهة حكومية أو للمهرجان أو للراعي."
TEST_PRICE_EN = "test price"
TEST_PRICE_AR = "سعر تجريبي"
NOT_HERE_EN = "not available from this town"
NOT_HERE_AR = "غير متاح من هذه البلدة"

# The page wears the Silah brand: its styles are shop.css (".ship") and brand/brand.css, through server/brand.py.

def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def options(choices: dict[str, tuple[str, str]], chosen: str | None) -> str:
    rows = []
    for key, (en, ar) in choices.items():
        selected = " selected" if key == chosen else ""
        rows.append(f'<option value="{esc(key)}"{selected}>{esc(en)} / {esc(ar)}</option>')
    return "".join(rows)


def form(town: str | None, city: str | None, kg: str | None) -> str:
    weight = esc(kg) if kg else "1"
    return (
        '<form method="get" action="/ship-quote" data-test="ship-form">'
        '<label>Seller town <span class="ar" lang="ar">بلدة البائع</span>'
        f'<select name="town" required>{options(SELLER_TOWNS, town)}</select></label>'
        '<label>Buyer city <span class="ar" lang="ar">مدينة المشتري</span>'
        f'<select name="city" required>{options(BUYER_CITIES, city)}</select></label>'
        '<label>Parcel weight, kg <span class="ar" lang="ar">وزن الطرد بالكيلوغرام</span>'
        f'<input name="kg" type="number" inputmode="decimal" min="{MIN_KG:g}" max="{MAX_KG:g}" step="0.1" value="{weight}" required></label>'
        '<button type="submit">Get test prices / اعرض الأسعار التجريبية</button>'
        "</form>"
    )


def days_text(quote: Quote) -> str:
    low, high = quote.days_min, quote.days_max
    if low is None:
        return "days not given by the carrier"
    if high is None or high == low:
        return "1 day" if low == 1 else f"{low} days"
    return f"{low} to {high} days"


def source_text(quote: Quote) -> str:
    if quote.source == FIXTURE and quote.status == NOT_AVAILABLE:
        text = "Example response kept in the repository, not live. Stand-in: invented to show this case, not the carrier's real coverage."
    elif quote.source == FIXTURE:
        text = "Example response kept in the repository, not live. Same price for every weight and city."
    else:
        text = "From the carrier's sandbox (test system) just now."
    if quote.cached:
        text += f" Saved answer from the last {TTL_SECONDS // 60} minutes."
    return text


def quote_row(quote: Quote) -> str:
    head = f'<span class="carrier">{esc(quote.carrier)}</span>'
    if quote.status == OK and quote.price_aed is not None:
        service = f'<div class="muted">{esc(quote.service)}</div>' if quote.service else ""
        body = (
            f'<div class="price" data-test="price">AED {quote.price_aed:,.2f}'
            f'<span class="tag" data-test="test-price">{TEST_PRICE_EN} / <span lang="ar">{TEST_PRICE_AR}</span></span></div>'
            f'<div data-test="days">{esc(days_text(quote))}</div>{service}'
        )
    elif quote.status == NOT_AVAILABLE:
        body = f'<div data-test="not-available">{NOT_HERE_EN} / <span lang="ar">{NOT_HERE_AR}</span></div>'
    elif quote.status == TIMEOUT:
        body = f'<div data-test="timeout">No answer within {TIMEOUT_SECONDS:g} seconds. Try again later.</div>'
    else:
        body = '<div data-test="error">Could not get a test price from this carrier.</div>'
    return (
        f'<li data-test="quote" data-carrier="{esc(quote.carrier)}" data-status="{esc(quote.status)}">'
        f'{head}{body}<div class="muted">{esc(source_text(quote))}</div></li>'
    )


def results(parcel: Parcel, quotes: list[Quote]) -> str:
    town_en, town_ar = SELLER_TOWNS[parcel.town]
    city_en, city_ar = BUYER_CITIES[parcel.city]
    rows = "".join(quote_row(q) for q in quotes)
    return (
        '<section class="results" data-test="results">'
        f"<h2>{esc(town_en)} to {esc(city_en)}, {parcel.kg:g} kg</h2>"
        f'<p class="ar" lang="ar" dir="rtl">{esc(town_ar)} إلى {esc(city_ar)}، {parcel.kg:g} كغ</p>'
        f'<ul class="quotes">{rows}</ul>'
        "</section>"
    )


def render(
    *,
    town: str | None = None,
    city: str | None = None,
    kg: str | None = None,
    parcel: Parcel | None = None,
    quotes: list[Quote] | None = None,
    error: str | None = None,
    standin: bool = True,
) -> str:
    from server import brand  # the shared look; imported here so shipping/ stays usable on its own

    band = f'<p class="band" data-test="band" role="status">{BAND}</p>' if standin else ""
    problem = f'<p class="error" role="alert" data-test="input-error">{esc(error)}</p>' if error else ""
    found = results(parcel, quotes) if parcel is not None and quotes is not None else ""
    about = brand.about(
        "About this prototype",
        [
            "<p>Silah does not book, carry or take payment for parcels. These are test prices, not offers.</p>",
            '<p lang="en">Arabic on this page: machine translated, not yet checked by a native speaker.</p>',
        ],
    )
    return (
        '<!doctype html><html lang="en" dir="ltr"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
        '<meta name="theme-color" content="#f7f3ec"><link rel="icon" href="data:,">'
        f"<title>Shipping test prices | Silah</title>{brand.STYLES}</head><body>"
        f"{band}{brand.header('/?lang=en')}"
        '<main class="page ship" data-test="ship">'
        '<h1>Shipping test prices</h1><p class="h1-ar ar" lang="ar" dir="rtl">أسعار شحن تجريبية</p>'
        "<p class=\"lead\">Compare what four carriers' test systems quote for one parcel inside the UAE.</p>"
        f"{problem}{form(town, city, kg)}{found}{about}"
        "</main>"
        f'<footer class="foot"><p>{esc(FOOTER_EN)}</p><p class="ar" lang="ar" dir="rtl">{esc(FOOTER_AR)}</p></footer>'
        "</body></html>"
    )
