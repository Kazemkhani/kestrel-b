"""The attack of 25 December on the read-back rule (server/heard.py), each fault in its shortest form.

On e05ef89 the first four tests fail. The lists these came from, labelled before they were run, are in
attack/out/orders/ (labelled.py, labelled_paths.py, labelled_rewordings.py)."""

from __future__ import annotations

import pytest

from server import heard, orders
from tests.phone.conftest import HEADERS, place_request, publish_call_shop, tok
from tests.spoken import SET, talk


@pytest.fixture()
def order(phone):
    publish_call_shop(phone)
    return place_request(phone, quantity=3)[0]


def answer(phone, code, hers, status="accepted", said=None, **more):
    """The tool is called, Silah says the server's sentence (or `said`), she says `hers`, the tool is called again."""
    body = {"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "she_said_yes": True, "order_code": code, "status": status, **more}
    first = phone.post(SET, headers=HEADERS, json={**body, "conversation": talk(("agent", "نأكد الطلب؟"), ("user", "إي"))}).json()
    assert first["saved"] is False
    call = talk(("tool", first), ("agent", said or first["say_this_en" if hers.isascii() else "say_this_ar"]), ("user", hers))
    return phone.post(SET, headers=HEADERS, json={**body, "conversation": call}).json()


@pytest.mark.parametrize("words", [
    "موب صح", "مهوب صح", "ليس صحيح", "ماني موافقة",                      # "not right" as the Gulf says it
    "إي لكن", "إي إذا جوا باجر", "Yes, if they pay first", "Yes, however the price changed",  # a yes with a "but" or an "if"
    "إي واحدة", "إي، علبة واحدة", "أيوه اتنين", "إي كرتونتين", "إي النص", "Yes, half", "Yes, a couple", "हाँ, दो", "جی، دو",  # another amount
    "طيب بعدين", "زين بشوف", "OK, let me check", "Okay, I'll call you back",  # "OK" as a filler, then putting it off
    "إي في مشكلة", "Yes, a problem", "هل السعر صح", "Is the price right", "أجّل الطلب", "إي لااا",
    "ji nahi", "जी नही", "हाँ लेकिन दो", "ہاں لیکن دو", "അതെ പക്ഷേ",
])
def test_a_no_a_but_or_another_amount_is_not_a_yes(phone, order, words):
    assert answer(phone, order, words)["saved"] is False and orders.get(order)["status"] == "waiting"


@pytest.mark.parametrize("words", ["أقدر", "أقدر عليه", "أقدر أقدر", "موافقة", "Yes I can", "Yes, I'll do it", "لا، أقدر"])
def test_i_can_said_to_we_refuse_it_does_not_save_a_no(phone, order, words):
    assert answer(phone, order, words, "declined")["saved"] is False and orders.get(order)["status"] == "waiting"


@pytest.mark.parametrize("words", ["إي، صح.", "نعم", "Yes, that's right", "Of course"])
def test_a_plain_yes_to_we_refuse_it_saves_the_no(phone, order, words):
    assert answer(phone, order, words, "declined")["saved"] is True and orders.get(order)["status"] == "declined"


@pytest.mark.parametrize("words", ["إي، صح.", "إي ثنتين", "Yes, two"])
def test_a_plain_yes_to_the_read_back_of_two_saves_two(phone, order, words):
    assert answer(phone, order, words, "changed", quantity=2)["saved"] is True and orders.get(order)["quantity_accepted"] == 2


@pytest.mark.parametrize("words", ["إي بس", "إي بس باجر", "إي واحدة بس", "إي بس السعر أربعين", "Yes, only one", "Yes, only if cash", "إي ثلاثة"])
def test_only_with_anything_else_beside_it_is_still_a_but(phone, order, words):
    assert answer(phone, order, words, "changed", quantity=2)["saved"] is False and orders.get(order)["status"] == "waiting"


def test_only_two_is_no_yes_to_the_read_back_of_three(phone, order):
    assert answer(phone, order, "إي ثنتين بس")["saved"] is False and answer(phone, order, "إي بس")["saved"] is False


@pytest.mark.parametrize("words", ["إي، صح.", "إي صح", "نعم", "إي نعم", "إيه، صح", "أيوه صح", "هيه، صح", "تمام", "Yes", "Yes, that's right.", "Yeah, that's correct", "Of course"])
def test_the_ordinary_ways_to_say_yes_still_save(phone, order, words):
    assert answer(phone, order, words)["saved"] is True and orders.get(order)["status"] == "accepted"


@pytest.mark.parametrize("words", ["Yesss, 2-3", "نعممم، ٢", "تم？", "OK, byeee", "نعم ولكن السعر قليل", "إي وبعدين", "إي وزيدي", "نعم والغي الطلب", "وأجّل الطلب", "أجّل", "بالضبط", "Yesss, no problem two", "Yes, 2/3"])
def test_what_an_earlier_version_let_in_is_asked_again(phone, order, words):
    assert answer(phone, order, words)["saved"] is False and orders.get(order)["status"] == "waiting"


@pytest.mark.parametrize("words", ["ما يخالف", "ما قصرتي", "ما شاء الله", "ولا يهمك", "لا هنتي", "لو سمحتي", "why not", "thank you", "ما فيها شي صح",
                                   "مو بالضبط", "موب تماماً", "ليس تماماً", "هي غالية", "تم؟", "Perfect, but two", "شكراً"])
def test_thanks_and_no_objection_alone_are_still_no_yes(phone, order, words):
    assert answer(phone, order, words)["saved"] is False and orders.get(order)["status"] == "waiting"


@pytest.mark.parametrize("status, words", [
    ("accepted", "بالضبط العكس"), ("accepted", "مستحيل تماماً"), ("accepted", "Exactly the opposite"), ("accepted", "Yes, cancel it"), ("accepted", "نعممم، ألغوا الطلب"), ("accepted", "نعممم، علبتييين"), ("accepted", "Yesss, twooo boxes"),
    ("accepted", "of no problem course"), ("accepted", "That thanks is fine"),
    ("declined", "I can't confirm that"), ("declined", "Yes, I can't hear you"), ("declined", "إي ما أقدر أسمعك"), ("declined", "ما عندي أي فكرة"),
    ("declined", "हाँ, कर सकती हूँ"), ("declined", "جی ہاں، کر سکتی ہوں"), ("declined", "إي موافقين"), ("declined", "Yes, we are able to"),
    # Clear to a person, but a word list cannot tell them from the ones above: nothing is saved and she is asked again.
    ("declined", "Yes, I can't"), ("declined", "إي ما أقدر"), ("changed", "Yes, only two"), ("changed", "إي، ثنتين بس"),
])
def test_when_in_doubt_nothing_is_saved_and_she_is_asked_again(phone, order, status, words):
    """Found by a second reviewer in a wider first version of this rule, which saved the first eight."""
    r = answer(phone, order, words, status, **({"quantity": 2} if status == "changed" else {}))
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"


def test_very_long_hostile_words_are_refused_quickly():
    import time
    start = time.monotonic()
    for text in ("one " + "hundred " * 155, "two " * 15000, "ما " * 20000, "ا" * 60000):
        assert not heard.clear_yes(text, {2.0})
    assert time.monotonic() - start < 3


def test_every_word_is_on_one_side_only():
    assert heard.YES & heard.NOT_YES == set() and heard.YES & heard.TAKES_BACK == set()
