"""WP-13: order codes and the ready-written Arabic order."""

import random
import re
from urllib.parse import unquote

from server import order

CODE = re.compile(r"^S00-[2-9A-HJ-NP-Z]{3}$")


def test_order_code_shape_and_alphabet():
    rng = random.Random(7)
    for _ in range(200):
        code = order.make_order_code("S-00", rng=rng)
        assert CODE.match(code), code
        assert not set(code.split("-")[1]) & set("0O1I")


def test_order_codes_are_unique_within_the_server():
    codes = {order.make_order_code("S-00") for _ in range(300)}
    assert len(codes) == 300


def test_arabic_message_fills_every_slot():
    text = order.message_ar(market="سوق تجريبي", product="تمر", unit="علبة ١ كيلو", code="S00-7K3")
    assert text.startswith("السلام عليكم")
    assert "سوق تجريبي" in text
    assert "تمر، علبة ١ كيلو" in text
    assert "S00-7K3" in text
    assert "{" not in text


def test_english_gloss_fills_every_slot():
    text = order.gloss_en(market="Stand-in market", product="Dates", unit="one-kilogram box", code="S00-7K3")
    assert text == (
        "Peace be upon you. I saw your products at Stand-in market. "
        "I would like to order: Dates, one-kilogram box. Order code: S00-7K3 (via Silah)."
    )


def test_wa_link_encodes_the_message():
    link = order.wa_link("971000000000", "السلام عليكم S00-7K3")
    assert link.startswith("https://wa.me/971000000000?text=")
    assert unquote(link.split("text=", 1)[1]) == "السلام عليكم S00-7K3"


def test_tap_hook_does_nothing_until_wp14():
    assert order.on_tap(sticker="000", seller_code="S-00", product_id="dates-1kg", order_code="S00-7K3") is None
