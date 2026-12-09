"""Order codes and the ready-written Arabic order (pack 04-PRODUCT-SILAH.md section 5.2).

The order code is the seller code without its hyphen, a hyphen, and three
characters from an alphabet with no 0, O, 1 or I, for example S02-7K3. It is
made at the tap, unique per tap, and lets the seller (and the funnel) tell a
Silah enquiry from any other message without anyone reading her chats.
"""

from __future__ import annotations

import secrets
from pathlib import Path
from urllib.parse import quote

TEMPLATES = Path(__file__).resolve().parent / "templates"
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"

_issued: set[str] = set()


def make_order_code(seller_code: str, rng=None) -> str:
    """A new order code for this seller, never repeated within this server process."""
    prefix = seller_code.replace("-", "")
    choose = rng.choice if rng is not None else secrets.choice
    for _ in range(1000):
        code = prefix + "-" + "".join(choose(ALPHABET) for _ in range(3))
        if code not in _issued:
            _issued.add(code)
            return code
    raise RuntimeError("no unused order code left for " + seller_code)


def _fill(name: str, **slots: str) -> str:
    text = (TEMPLATES / name).read_text(encoding="utf-8").strip()
    return text.format(**slots)


def message_ar(market: str, product: str, unit: str, code: str) -> str:
    """The Arabic order text. Draft: a native Arabic speaker checks the template (CHECKS.md)."""
    return _fill("order_ar.txt", market=market, product=product, unit=unit, code=code)


def gloss_en(market: str, product: str, unit: str, code: str) -> str:
    """English gloss for judges. Never sent."""
    return _fill("order_en_gloss.txt", market=market, product=product, unit=unit, code=code)


def wa_link(digits: str, text: str) -> str:
    return f"https://wa.me/{digits}?text={quote(text, safe='')}"


def on_tap(sticker: str, seller_code: str, product_id: str, order_code: str) -> None:
    """Tap hook. Does nothing until WP-14 logs the tap event."""
    return None
