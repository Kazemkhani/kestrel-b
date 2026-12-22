"""The /ship-quote page, in the Silah brand: what delivery costs, as a parcel tag on its string.

One language at a time, English or Arabic (?lang=ar, a whole right-to-left page), like the home and sellers
pages. The title sits on a Sand Light field stitched along its foot, like the shop's stall name; the form is
plain on the page; the four carriers' prices hang on the same parcel tag the home page shows, on a Sand Ink
field. Every price says "test price" and where it came from; the longer honesty notes are gathered in the
"About this prototype" panel. Works without JavaScript and makes no request to another address.
"""

from __future__ import annotations

import html
from urllib.parse import urlencode

from shipping.cache import TTL_SECONDS
from shipping.models import FIXTURE, NOT_AVAILABLE, OK, TIMEOUT, Quote
from shipping.places import (
    BUYER_CITIES,
    CITY_COUNTRY,
    CONTENTS,
    COUNTRIES,
    CUSTOMS_VALUE_AED,
    MAX_KG,
    MIN_KG,
    SELLER_TOWNS,
    Parcel,
)
from shipping.quote import TIMEOUT_SECONDS

LANGS = ("en", "ar")
WEIGHTS = (1, 2, 3, 4, 5)

# The page's own words. The Arabic is a machine translation, not yet checked by a native speaker (said in the panel).
WORDS: dict[str, dict[str, str]] = {
    "en": {
        "title": "What delivery costs | Silah",
        "kicker": "Shipping test prices",
        "h1": "What delivery costs",
        "lead": "One parcel from Al Dhafra, four carriers. Inside the UAE or to a neighbouring country.",
        "from": "From",
        "to": "To",
        "weight": "Weight",
        "kg": "kg",
        "go": "Get test prices",
        "route": "{town} to {city}, {kg} kg",
        "abroad": "{country}. Duties and taxes not included.",
        "test_price": "test price",
        "not_here": "not available from this town",
        "timeout": "no answer within {s} seconds",
        "error": "could not get a test price",
        "days_none": "days not given",
        "day_one": "1 day",
        "days": "{n} days",
        "days_range": "{a} to {b} days",
        "src_fixture": "example response, not live",
        "src_sandbox": "carrier's test system, just now",
        "src_cached": "carrier's test system, saved within {m} minutes",
        "err_town": "Choose one of the four seller towns.",
        "err_city": "Choose a destination from the list.",
        "err_kg": "Weight must be from 1 to 5 kg.",
        "about_connect": "Silah does not book, carry or take payment for parcels. Any price marked “example response” is one we invented to show the page: no carrier gave it, and it is not an offer.",
        "about_fixture": "“Example response” means no carrier was asked: the answer is kept in the repository until carrier keys are set, and it is the same for every weight and city.",
        "about_standin": "“Not available from this town” is stand-in data here, invented to show that case. It is not a carrier's real coverage.",
        "about_abroad": "Outside the UAE each carrier is told the parcel holds {contents}, worth {value} AED for customs. Food sent abroad must meet the destination's customs and food rules.",
        "about_cache": "An answer is kept for {m} minutes, so asking again does not call the carriers again.",
    },
    "ar": {
        "title": "كم يكلّف التوصيل | صِلة",
        "kicker": "أسعار شحن تجريبية",
        "h1": "كم يكلّف التوصيل",
        "lead": "طرد واحد من الظفرة، وأربع شركات شحن. داخل الإمارات أو إلى دولة مجاورة.",
        "from": "من",
        "to": "إلى",
        "weight": "الوزن",
        "kg": "كغ",
        "go": "اعرض الأسعار التجريبية",
        "route": "من {town} إلى {city}، {kg} كغ",
        "abroad": "{country}. الرسوم الجمركية والضرائب غير مشمولة.",
        "test_price": "سعر تجريبي",
        "not_here": "غير متاح من هذه البلدة",
        "timeout": "لا رد خلال {s} ثوانٍ",
        "error": "تعذّر الحصول على سعر تجريبي",
        "days_none": "المدة غير مذكورة",
        "day_one": "يوم واحد",
        "days": "{n} أيام",
        "days_range": "من {a} إلى {b} أيام",
        "src_fixture": "رد نموذجي، ليس مباشراً",
        "src_sandbox": "من نظام الاختبار لدى الشركة، الآن",
        "src_cached": "من نظام الاختبار لدى الشركة، محفوظ خلال {m} دقيقة",
        "err_town": "اختر إحدى بلدات البائع الأربع.",
        "err_city": "اختر وجهة من القائمة.",
        "err_kg": "يجب أن يكون الوزن من 1 إلى 5 كغ.",
        "about_connect": "صِلة لا تحجز الطرود ولا تنقلها ولا تتقاضى ثمنها. كل سعر عليه «رد نموذجي» اخترعناه لعرض الصفحة: لم تعطه أي شركة، وليس عرضاً.",
        "about_fixture": "«رد نموذجي» يعني أنه لم يُسأل أي ناقل: الرد محفوظ في المستودع إلى أن تُضبط مفاتيح الشركات، وهو نفسه لكل وزن ومدينة.",
        "about_standin": "«غير متاح من هذه البلدة» هنا بيانات تجريبية مخترعة لعرض هذه الحالة، وليست التغطية الحقيقية لأي شركة.",
        "about_abroad": "خارج الإمارات تُبلَّغ كل شركة أن الطرد يحوي تموراً ومنتجات تمور بقيمة {value} درهم للجمارك. يجب أن يستوفي الطعام المرسل إلى الخارج قواعد الجمارك والغذاء في بلد الوصول.",
        "about_cache": "يُحفظ الرد {m} دقيقة، فلا تُسأل الشركات مرة أخرى عند تكرار السؤال.",
    },
}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def pick_lang(lang: str | None) -> str:
    return lang if lang in LANGS else "en"


def name(pair: tuple[str, str], lang: str) -> str:
    return pair[1] if lang == "ar" else pair[0]


def number(value: float) -> str:
    return f"{value:g}"


def town_options(chosen: str | None, lang: str) -> str:
    return "".join(
        f'<option value="{esc(key)}"{" selected" if key == chosen else ""}>{esc(name(pair, lang))}</option>'
        for key, pair in SELLER_TOWNS.items()
    )


def city_options(chosen: str | None, lang: str) -> str:
    """The destinations grouped by country, the UAE first."""
    groups = []
    for code, country in COUNTRIES.items():
        cities = "".join(
            f'<option value="{esc(key)}"{" selected" if key == chosen else ""}>{esc(name(BUYER_CITIES[key], lang))}</option>'
            for key, where in CITY_COUNTRY.items()
            if where == code
        )
        groups.append(f'<optgroup label="{esc(name(country, lang))}">{cities}</optgroup>')
    return "".join(groups)


def weight_chips(kg: str | None, lang: str) -> str:
    """1 to 5 kg as large chips (radio buttons). A weight typed into the address, such as 2.5, gets its own chip."""
    w = WORDS[lang]
    try:
        current = float(kg) if kg else 1.0
    except ValueError:
        current = 1.0
    values = list(WEIGHTS)
    if MIN_KG <= current <= MAX_KG and current not in values:
        values = sorted(values + [current])
    chips = []
    for value in values:
        checked = " checked" if value == current else ""
        chips.append(
            f'<label class="kg-chip"><input type="radio" name="kg" value="{number(value)}"{checked} required>'
            f"<span><bdi>{number(value)}</bdi> {esc(w['kg'])}</span></label>"
        )
    return "".join(chips)


def form(town: str | None, city: str | None, kg: str | None, lang: str) -> str:
    w = WORDS[lang]
    return (
        '<form class="ship-form" method="get" action="/ship-quote" data-test="ship-form">'
        f'<input type="hidden" name="lang" value="{lang}">'
        f'<label class="ship-field"><span class="ship-label">{esc(w["from"])}</span>'
        f'<span class="ship-select"><select name="town" required>{town_options(town, lang)}</select></span></label>'
        f'<label class="ship-field"><span class="ship-label">{esc(w["to"])}</span>'
        f'<span class="ship-select"><select name="city" required>{city_options(city, lang)}</select></span></label>'
        f'<fieldset class="ship-field"><legend class="ship-label">{esc(w["weight"])}</legend>'
        f'<div class="kg-chips">{weight_chips(kg, lang)}</div></fieldset>'
        f'<button type="submit" class="ship-go" name="go" value="1" data-test="ship-go">{esc(w["go"])}</button>'
        "</form>"
    )


def days_text(quote: Quote, lang: str) -> str:
    w = WORDS[lang]
    low, high = quote.days_min, quote.days_max
    if low is None:
        return w["days_none"]
    if high is None or high == low:
        return w["day_one"] if low == 1 else w["days"].format(n=low)
    return w["days_range"].format(a=low, b=high)


def source_text(quote: Quote, lang: str) -> str:
    w = WORDS[lang]
    if quote.source == FIXTURE:
        return w["src_fixture"]
    return w["src_cached"].format(m=TTL_SECONDS // 60) if quote.cached else w["src_sandbox"]


def price_text(value: float, lang: str) -> str:
    return f"{value:,.2f} درهم" if lang == "ar" else f"AED {value:,.2f}"


def quote_row(quote: Quote, lang: str) -> str:
    w = WORDS[lang]
    source = esc(source_text(quote, lang))
    if quote.status == OK and quote.price_aed is not None:
        value = f'<span class="v" data-test="price"><bdi>{esc(price_text(quote.price_aed, lang))}</bdi></span>'
        note = (
            f'<span class="t"><span data-test="test-price">{esc(w["test_price"])}</span>, '
            f'<span data-test="days">{esc(days_text(quote, lang))}</span>, {source}</span>'
        )
    elif quote.status == NOT_AVAILABLE:
        value = f'<span class="v none" data-test="not-available">{esc(w["not_here"])}</span>'
        note = f'<span class="t">{source}</span>'
    elif quote.status == TIMEOUT:
        value = f'<span class="v none" data-test="timeout">{esc(w["timeout"].format(s=number(TIMEOUT_SECONDS)))}</span>'
        note = ""
    else:
        value = f'<span class="v none" data-test="error">{esc(w["error"])}</span>'
        note = ""
    return (
        f'<li data-test="quote" data-carrier="{esc(quote.carrier)}" data-status="{esc(quote.status)}">'
        f'<span class="c">{esc(quote.carrier)}</span>{value}{note}</li>'
    )


TAG_STRING = (
    '<svg class="ship-tag-string" viewBox="0 0 120 70" aria-hidden="true" focusable="false">'
    '<path d="M60 66C57 40 34 28 18 4M60 66c5-24 28-38 46-62" fill="none" stroke="currentColor" '
    'stroke-width="2.5" stroke-linecap="round"/></svg>'
)


def results(parcel: Parcel, quotes: list[Quote], lang: str) -> str:
    w = WORDS[lang]
    route = w["route"].format(
        town=name(SELLER_TOWNS[parcel.town], lang), city=name(BUYER_CITIES[parcel.city], lang), kg=number(parcel.kg)
    )
    abroad = (
        f'<p class="ship-abroad" data-test="abroad">{esc(w["abroad"].format(country=name(COUNTRIES[parcel.country], lang)))}</p>'
        if parcel.international
        else ""
    )
    rows = "".join(quote_row(q, lang) for q in quotes)
    return (
        '<section class="ship-results bleed field sandink" data-test="results" aria-live="polite">'
        f'{TAG_STRING}<div class="ship-card ship-tag"><h2 class="ship-route">{esc(route)}</h2>{abroad}'
        f'<ul class="ship-rows">{rows}</ul></div></section>'
    )


def about_lines(lang: str, quotes: list[Quote] | None, parcel: Parcel | None) -> list[str]:
    from server import shop  # the shop's shared words: the machine-translation note

    w = WORDS[lang]
    lines = [w["about_connect"]]
    quotes = quotes or []
    if any(q.source == FIXTURE for q in quotes):
        lines.append(w["about_fixture"])
    if any(q.source == FIXTURE and q.status == NOT_AVAILABLE for q in quotes):
        lines.append(w["about_standin"])
    if parcel is not None and parcel.international:
        lines.append(w["about_abroad"].format(contents=CONTENTS.lower(), value=CUSTOMS_VALUE_AED))
    lines.append(w["about_cache"].format(m=TTL_SECONDS // 60))
    if lang == "ar":
        lines.append(shop.strings("ar")["mt_note"])
    return [f"<p>{esc(line)}</p>" for line in lines]


def header(lang: str, town: str | None, city: str | None, kg: str | None, asked: bool = False) -> str:
    """The shared top bar: the mark, a link to the same page in the other language (with the prices again only
    if the visitor had already asked for them), and the demo shop."""
    from server import brand, home

    other = "ar" if lang == "en" else "en"
    words = home.words()
    query = {k: v for k, v in (("town", town), ("city", city), ("kg", kg)) if v} | {"lang": other}
    if asked:
        query["go"] = "1"
    switch = (
        f'<a class="bar-link" href="/ship-quote?{esc(urlencode(query))}" lang="{other}" hreflang="{other}" '
        f'data-test="lang-switch">{esc(words[lang]["other_lang_name"])}</a>'
    )
    cta = f'<a class="button" href="/s/000?lang={lang}">{esc(words[lang]["cta"])}</a>'
    return brand.header(f"/?lang={lang}", switch + cta)


def render(
    *,
    town: str | None = None,
    city: str | None = None,
    kg: str | None = None,
    parcel: Parcel | None = None,
    quotes: list[Quote] | None = None,
    error: str | None = None,
    standin: bool = True,
    lang: str = "en",
    asked: bool = False,
) -> str:
    """The whole page. `error` is the field that was wrong (town, city or kg), shown in the page's language."""
    from server import brand, shop  # the shared look; imported here so shipping/ stays usable on its own

    lang = pick_lang(lang)
    w = WORDS[lang]
    direction = "rtl" if lang == "ar" else "ltr"
    problem = (
        f'<p class="ship-error" role="alert" data-test="input-error">{esc(w.get("err_" + error, w["err_city"]))}</p>'
        if error
        else ""
    )
    found = results(parcel, quotes, lang) if parcel is not None and quotes is not None else ""
    about = brand.about(shop.strings(lang)["about_title"], about_lines(lang, quotes, parcel), lang, direction)
    return (
        f'<!doctype html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
        '<meta name="robots" content="noindex"><meta name="theme-color" content="#f7f3ec"><link rel="icon" href="data:,">'
        f"<title>{esc(w['title'])}</title>{brand.styles(direction)}</head><body>"
        f"{shop.band(standin)}{header(lang, town, city, kg, asked)}"
        '<main class="page ship" data-test="ship">'
        '<header class="ship-hero bleed field sandlight">'
        f'<p class="ship-kicker">{esc(w["kicker"])}</p><h1 class="display">{esc(w["h1"])}</h1>'
        f'<p class="ship-lead">{esc(w["lead"])}</p></header>'
        f"{problem}{form(town, city, kg, lang)}{found}{about}"
        "</main>"
        f"{shop.footer(lang)}"
        "</body></html>"
    )
