"""Shipping test prices for one parcel from Al Dhafra, inside the UAE or to a neighbouring Gulf country.

Entry point for the server: respond(town, city, kg, bundle_fixture, lang) -> (html, status).
"""

from __future__ import annotations

from shipping import page
from shipping.models import FIXTURE
from shipping.places import BadInput, parse
from shipping.quote import get_quotes


async def respond(
    town: str | None,
    city: str | None,
    kg: str | None,
    bundle_fixture: bool,
    lang: str | None = None,
    go: str | None = None,
) -> tuple[str, int]:
    """The /ship-quote page. Prices appear only once the visitor presses "Get test prices" (the button sends
    go=1). A link with town, city and kg but no go only fills in the form. Bad values after the button: the
    form and a 400."""
    lang = page.pick_lang(lang)
    if not go:
        return page.render(town=town, city=city, kg=kg, standin=bundle_fixture, lang=lang), 200
    try:
        parcel = parse(town, city, kg)
    except BadInput as problem:
        return page.render(town=town, city=city, kg=kg, error=problem.field, standin=bundle_fixture, lang=lang, asked=True), 400
    quotes = await get_quotes(parcel)
    standin = bundle_fixture or any(q.source == FIXTURE for q in quotes)
    return page.render(town=town, city=city, kg=kg, parcel=parcel, quotes=quotes, standin=standin, lang=lang, asked=True), 200
