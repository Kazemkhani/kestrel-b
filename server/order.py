"""Order codes and the ready-written Arabic order (pack 04-PRODUCT-SILAH.md section 5.2).

The order code is the seller code without its hyphen, a hyphen, and six
characters from an alphabet with no 0, O, 1 or I, for example S02-7K3QMA
(docs/CONTRACT.md section 5). It is made at the tap and lets the seller (and
the funnel) tell a Silah enquiry from any other message without anyone
reading her chats.

32 to the power 6 is about 1.07 billion codes per seller, so a repeat is
negligible at festival scale. The server also refuses a repeat among its most
recent RECENT_MAX codes, held in a bounded store; it never raises and never
runs out: after MAX_TRIES draws it returns the last draw.
"""

from __future__ import annotations

import secrets
from collections import OrderedDict
from pathlib import Path
from urllib.parse import quote

TEMPLATES = Path(__file__).resolve().parent / "templates"
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
SUFFIX_LENGTH = 6
RECENT_MAX = 20_000
MAX_TRIES = 8

_recent: OrderedDict[str, None] = OrderedDict()


def clear_recent() -> None:
    _recent.clear()


def recent_count() -> int:
    return len(_recent)


def _remember(code: str) -> None:
    _recent[code] = None
    _recent.move_to_end(code)
    while len(_recent) > RECENT_MAX:
        _recent.popitem(last=False)


def make_order_code(seller_code: str, rng=None, store: bool = True) -> str:
    """A new order code for this seller; not among the recent codes unless every draw collided.

    store=False (a tap that is not counted) makes a code of the same shape but
    never keeps it, so uncounted traffic cannot fill the store."""
    prefix = seller_code.replace("-", "")
    choose = rng.choice if rng is not None else secrets.choice
    code = ""
    for _ in range(MAX_TRIES if store else 1):
        code = prefix + "-" + "".join(choose(ALPHABET) for _ in range(SUFFIX_LENGTH))
        if code not in _recent:
            break
    if store:
        _remember(code)
    return code


def _fill(name: str, **slots: str) -> str:
    text = (TEMPLATES / name).read_text(encoding="utf-8").strip()
    if not slots.get("unit"):  # the seller said no unit: drop it rather than leave an empty slot
        text = text.replace("، {unit}", "").replace(", {unit}", "")
    return text.format(**slots)


def message_ar(market: str, product: str, unit: str, code: str | None) -> str:
    """The Arabic order text, with the order code, or without it if no code could be made.

    Draft: a native Arabic speaker checks the templates (CHECKS.md)."""
    if code is None:
        return _fill("order_ar_nocode.txt", market=market, product=product, unit=unit)
    return _fill("order_ar.txt", market=market, product=product, unit=unit, code=code)


def gloss_en(market: str, product: str, unit: str, code: str | None) -> str:
    """English gloss for judges. Never sent."""
    if code is None:
        return _fill("order_en_gloss_nocode.txt", market=market, product=product, unit=unit)
    return _fill("order_en_gloss.txt", market=market, product=product, unit=unit, code=code)


def wa_link(digits: str, text: str) -> str:
    return f"https://wa.me/{digits}?text={quote(text, safe='')}"


def on_tap(sticker: str, seller_code: str, product_id: str, order_code: str | None, visitor: str | None = None,
           fixture: bool = False, team_device: bool = False) -> None:
    """Tap hook: write the tap event (server/events.py). A tap with no order code cannot be joined to the
    seller's confirmation, so it is not written; the page is served either way."""
    if order_code is None:
        return None
    from server import events

    events.record("tap", sticker, seller_code, product_id=product_id, order_code=order_code, visitor=visitor,
                  fixture=fixture, team_device=team_device)
    return None
