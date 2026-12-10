"""Shipping test prices for one parcel inside the UAE, from four carriers' sandboxes.

Entry point for the server: respond(town, city, kg) -> (html, status).
"""

from __future__ import annotations

from shipping import page
from shipping.models import FIXTURE
from shipping.places import BadInput, parse
from shipping.quote import get_quotes


async def respond(town: str | None, city: str | None, kg: str | None, bundle_fixture: bool) -> tuple[str, int]:
    """The /ship-quote page. No values: the form alone. Bad values: the form and a 400."""
    if town is None and city is None and kg is None:
        return page.render(standin=bundle_fixture), 200
    try:
        parcel = parse(town, city, kg)
    except BadInput as problem:
        return page.render(town=town, city=city, kg=kg, error=str(problem), standin=bundle_fixture), 400
    quotes = await get_quotes(parcel)
    standin = bundle_fixture or any(q.source == FIXTURE for q in quotes)
    return page.render(town=town, city=city, kg=kg, parcel=parcel, quotes=quotes, standin=standin), 200
