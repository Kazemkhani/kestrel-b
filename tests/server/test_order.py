"""WP-13: order codes and the ready-written Arabic order."""

import random
import re
from urllib.parse import unquote

import pytest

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


CATALOGUE = [
    {"product_id": "khalas", "names": {"ar": "تمر خلاص"}, "unit_label": {"ar": "العلبة كيلو"}, "price": {"value": 35.0}},
    {"product_id": "syrup", "names": {"ar": "دبس تمر"}, "unit_label": {"ar": "القارورة"}, "price": {"value": 17.5}},
    {"product_id": "luqaimat", "names": {"ar": "اللقيمات"}, "unit_label": {}, "price": {"value": None}},
] + [{"product_id": f"x{n}", "names": {"ar": "صنف"}, "price": {"value": 1}} for n in range(10)]


def picked(text):
    items = order.parse_items(text, CATALOGUE)
    return None if items is None else [(p["product_id"], n) for p, n in items]


def test_a_list_of_products_is_read_in_the_order_it_was_written():
    assert picked("syrup:1,khalas:20") == [("syrup", 1), ("khalas", 20)]


def test_the_same_product_twice_is_added_together_up_to_twenty():
    assert picked("khalas:2,syrup:1,khalas:3") == [("khalas", 5), ("syrup", 1)]
    assert picked("khalas:15,khalas:15") == [("khalas", 20)]


@pytest.mark.parametrize("text", [None, "", ",", "khalas", "khalas:", "khalas:0", "khalas:21", "khalas:-1", "khalas:1.5",
                                  "khalas:٢", "khalas:2 ", "khalas:2,", "camel:1", "khalas:1,camel:1", "khalas:02",
                                  "khalas:2\n", "khalas:1," * 200 + "khalas:1",
                                  ",".join(f"x{n}:1" for n in range(10)) + ",khalas:1,syrup:1,luqaimat:1"])
def test_anything_wrong_in_the_list_is_no_order(text):
    assert picked(text) is None


def test_everything_a_shop_can_hold_fits_in_one_order():
    from onboard.pipeline import MAX_PRODUCTS

    assert order.MAX_DIFFERENT == MAX_PRODUCTS == 12  # so a buyer can never meet the limit
    assert len(picked(",".join(f"x{n}:1" for n in range(10)) + ",khalas:1,syrup:1")) == 12
    long = [dict(CATALOGUE[0], product_id="a" * 40 + f"-{n}") for n in range(12)]
    assert len(order.parse_items(",".join(f"{p['product_id']}:20" for p in long), long)) == 12


def test_a_products_mark_changes_with_what_the_buyer_sees_and_with_nothing_else():
    a = CATALOGUE[0]
    assert order.mark(a) == order.mark(dict(a, photo="x.jpg"))
    assert len({order.mark(p) for p in (a, dict(a, price={"value": 36.0}), dict(a, names={"ar": "دبس"}), dict(a, unit_label={"ar": "كيس"}),
                                        dict(a, product_id="b"))}) == 5


def test_the_message_for_several_products_has_a_line_each_and_one_total():
    text = order.message_items_ar("ليوا", order.parse_items("khalas:2,syrup:1,luqaimat:1", CATALOGUE), "S00-7K3QMA")
    assert text == (
        "السلام عليكم، رأيت منتجاتكم في ليوا.\nأرغب في طلب:\n2 × تمر خلاص، العلبة كيلو\n1 × دبس تمر، القارورة\n"
        "1 × اللقيمات (كم السعر؟)\nالمجموع: 87.5 درهم، بدون التوصيل\nرمز الطلب: S00-7K3QMA\n(عبر صِلة)"
    )


def test_no_priced_product_no_total_and_no_code_no_code_line():
    text = order.message_items_ar("ليوا", order.parse_items("luqaimat:2", CATALOGUE), None)
    assert text == "السلام عليكم، رأيت منتجاتكم في ليوا.\nأرغب في طلب:\n2 × اللقيمات (كم السعر؟)\n(عبر صِلة)"


def test_braces_in_a_sellers_words_cannot_break_or_fill_the_message():
    odd = [{"product_id": "a", "names": {"ar": "{code} {x}"}, "price": {"value": 5}}]
    assert "1 × {code} {x}" in order.message_items_ar("ليوا", [(odd[0], 1)], "S00-7K3QMA")


def test_one_product_keeps_its_old_sentence():
    assert order.message_ar("ليوا", "تمر خلاص", "العلبة كيلو", "S00-7K3QMA") == (
        "السلام عليكم، رأيت منتجاتكم في ليوا. أرغب في طلب: تمر خلاص، العلبة كيلو. رمز الطلب: S00-7K3QMA (عبر صِلة)")


def test_a_large_total_is_written_in_digits():
    assert [order.amount(v) for v in (35.0, 52.5, 1_500_000.0)] == ["35", "52.5", "1500000"]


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
