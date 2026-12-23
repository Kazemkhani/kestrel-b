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

import hashlib
import json
import re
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


def code_from(seller_code: str, seed: bytes) -> str:
    """The code these secret bytes stand for: the same bytes give the same code."""
    return seller_code.replace("-", "") + "-" + "".join(ALPHABET[b % 32] for b in seed[:SUFFIX_LENGTH])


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


MAX_DIFFERENT = 12  # different products in one order: as many as a shop can hold (onboard/pipeline.py MAX_PRODUCTS)
MAX_COUNT = 20
_ITEM = re.compile(r"([A-Za-z0-9][A-Za-z0-9_-]{0,63}):([1-9]|1[0-9]|20)")


def parse_items(text: str | None, products: list[dict]) -> list[tuple[dict, int]] | None:
    """What the buyer chose, from ?i=khalas-dates:2,date-syrup:1, in the order it was written. None if any part is
    wrong (an unknown product, a count that is not 1 to 20, more than twelve products): an order is never guessed.
    The same product twice is added together, up to 20."""
    if not text or len(text) > 900:
        return None
    known = {p.get("product_id"): p for p in products}
    counts: dict[str, int] = {}
    for part in text.split(","):
        found = _ITEM.fullmatch(part)
        if found is None or found[1] not in known:
            return None
        counts[found[1]] = min(MAX_COUNT, counts.get(found[1], 0) + int(found[2]))
    return [(known[k], n) for k, n in counts.items()] if len(counts) <= MAX_DIFFERENT else None


def mark(product: dict) -> str:
    """A short mark of what a buyer sees of a product: which one it is, its unit and its price. It travels with the order
    (?k= on a link, "mark" in the form), so an order made from an open page is never stored or sent at another price, or
    for another product under the same id, without the buyer being told."""
    seen = [product.get("product_id"), (product.get("names") or {}).get("ar"), (product.get("unit_label") or {}).get("ar"),
            (product.get("price") or {}).get("value")]
    return hashlib.sha256(json.dumps(seen, ensure_ascii=False).encode()).hexdigest()[:8]


def marks(items: list[tuple[dict, int]]) -> str:
    return ",".join(mark(product) for product, _ in items)


def amount(value: float) -> str:
    """35, 52.5: whole dirhams without a point, and never the 1e+06 that :g gives a large total."""
    return f"{value:.2f}".rstrip("0").rstrip(".") if value % 1 else str(int(value))


def message_items_ar(market: str, items: list[tuple[dict, int]], code: str | None) -> str:
    """The Arabic order for one or several products: a line each, then the total of those with a price. A product with
    no price asks for it on its own line and is never added as nothing. Draft, like the other (CHECKS.md)."""
    lines, total = [], None
    for product, count in items:
        name = (product.get("names") or {}).get("ar") or product["product_id"]
        unit = (product.get("unit_label") or {}).get("ar")
        price = (product.get("price") or {}).get("value")
        lines.append(f"{count} × {name}" + (f"، {unit}" if unit else "") + (" (كم السعر؟)" if price is None else ""))
        if price is not None:
            total = (total or 0) + price * count
    text = (TEMPLATES / "order_ar_items.txt").read_text(encoding="utf-8").strip()
    absent = [slot for slot, value in (("{total}", total), ("{code}", code)) if value is None]
    text = "\n".join(row for row in text.split("\n") if not any(slot in row for slot in absent))
    return text.format(market=market, lines="\n".join(lines), total=amount(total or 0), code=code)


def wa_link(digits: str, text: str) -> str:
    """Her WhatsApp with the message ready. No digits: WhatsApp asks who to send it to (the sample shop)."""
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
