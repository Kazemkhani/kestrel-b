"""WP-13: order codes and the ready-written Arabic order."""

import random
import re
from urllib.parse import unquote

from server import order

CODE = re.compile(r"^S00-[2-9A-HJ-NP-Z]{6}$")


def test_order_code_shape_and_alphabet():
    rng = random.Random(7)
    for _ in range(200):
        code = order.make_order_code("S-00", rng=rng)
        assert CODE.match(code), code
        assert not set(code.split("-")[1]) & set("0O1I")


def test_order_codes_are_unique_within_the_recent_window():
    codes = [order.make_order_code("S-00") for _ in range(300)]
    assert len(set(codes)) == 300


def test_many_thousands_of_codes_without_error_and_with_bounded_memory():
    order.clear_recent()
    codes = [order.make_order_code("S-00") for _ in range(50_000)]
    assert all(CODE.match(c) for c in codes[-1000:])
    assert order.recent_count() <= order.RECENT_MAX
    window = codes[-order.RECENT_MAX:]
    assert len(set(window)) == len(window)


def test_code_generation_never_raises_even_when_every_draw_collides():
    class Stuck:
        def choice(self, alphabet):
            return alphabet[0]

    order.clear_recent()
    codes = [order.make_order_code("S-00", rng=Stuck()) for _ in range(100)]
    assert codes[0] == "S00-222222"
    assert all(CODE.match(c) for c in codes)


def test_recent_codes_are_per_seller():
    order.clear_recent()
    class Stuck:
        def choice(self, alphabet):
            return alphabet[0]

    assert order.make_order_code("S-01", rng=Stuck()) == "S01-222222"
    assert order.make_order_code("S-02", rng=Stuck()) == "S02-222222"


def test_arabic_message_fills_every_slot():
    text = order.message_ar(market="سوق تجريبي", product="تمر", unit="علبة ١ كيلو", code="S00-7K3QMA")
    assert text.startswith("السلام عليكم")
    assert "سوق تجريبي" in text
    assert "تمر، علبة ١ كيلو" in text
    assert "S00-7K3QMA" in text
    assert "{" not in text


def test_english_gloss_fills_every_slot():
    text = order.gloss_en(market="Stand-in market", product="Dates", unit="one-kilogram box", code="S00-7K3QMA")
    assert text == (
        "Peace be upon you. I saw your products at Stand-in market. "
        "I would like to order: Dates, one-kilogram box. Order code: S00-7K3QMA (via Silah)."
    )


def test_wa_link_encodes_the_message():
    link = order.wa_link("971000000000", "السلام عليكم S00-7K3QMA")
    assert link.startswith("https://wa.me/971000000000?text=")
    assert unquote(link.split("text=", 1)[1]) == "السلام عليكم S00-7K3QMA"


def test_tap_hook_does_nothing_until_wp14():
    assert order.on_tap(sticker="000", seller_code="S-00", product_id="dates-1kg", order_code="S00-7K3QMA") is None


def test_an_unstored_code_has_the_same_shape_and_is_not_kept():
    order.clear_recent()
    code = order.make_order_code("S-00", store=False)
    assert CODE.match(code)
    assert order.recent_count() == 0
