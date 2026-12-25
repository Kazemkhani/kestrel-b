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


@pytest.mark.parametrize("words", ["إي ما أقدر", "صح ما عندي", "Yes, I can't", "Right, I cannot do it", "إي، صح."])
def test_yes_i_cannot_said_to_we_refuse_it_saves_the_no(phone, order, words):
    assert answer(phone, order, words, "declined")["saved"] is True and orders.get(order)["status"] == "declined"


@pytest.mark.parametrize("words", ["إي، ثنتين بس", "إي بس ثنتين", "صح، بس علبتين", "Yes, only two", "Yes, just two", "إي، صح."])
def test_yes_only_two_said_to_the_read_back_of_two_saves_two(phone, order, words):
    assert answer(phone, order, words, "changed", quantity=2)["saved"] is True and orders.get(order)["quantity_accepted"] == 2


@pytest.mark.parametrize("words", ["إي بس", "إي بس باجر", "إي واحدة بس", "إي بس السعر أربعين", "Yes, only one", "Yes, only if cash", "إي ثلاثة"])
def test_only_with_anything_else_beside_it_is_still_a_but(phone, order, words):
    assert answer(phone, order, words, "changed", quantity=2)["saved"] is False and orders.get(order)["status"] == "waiting"


def test_only_two_is_no_yes_to_the_read_back_of_three(phone, order):
    assert answer(phone, order, "إي ثنتين بس")["saved"] is False and answer(phone, order, "إي بس")["saved"] is False


@pytest.mark.parametrize("words", [
    "بالضبط", "تماماً", "مزبوط", "أيوه مظبوط", "تم", "اتفقنا", "إييي", "نعممم",          # "exactly", "done", a drawn-out yes
    "إي صح، ما قصرتي", "إي صح، لا هنتي", "إي ما شاء الله صح", "إي ولا يهمك", "إي ما يخالف", "إي ما عندي مانع", "أيوه مش مشكلة",
    "Perfect, thank you", "Of course, no problem", "That is fine", "Yes, no issue", "Yes, why not", "Tamam", "Is correct",
])
def test_ordinary_ways_to_say_yes_are_a_yes(phone, order, words):
    assert answer(phone, order, words)["saved"] is True and orders.get(order)["status"] == "accepted"


@pytest.mark.parametrize("words", ["ما يخالف", "ما قصرتي", "ما شاء الله", "ولا يهمك", "لا هنتي", "لو سمحتي", "why not", "thank you", "ما فيها شي صح",
                                   "مو بالضبط", "موب تماماً", "ليس تماماً", "هي غالية", "تم؟", "Perfect, but two", "شكراً"])
def test_thanks_and_no_objection_alone_are_still_no_yes(phone, order, words):
    assert answer(phone, order, words)["saved"] is False and orders.get(order)["status"] == "waiting"


def test_the_agent_is_told_when_its_own_wording_blocked_her_yes(phone, order):
    """english-3 of 25 December: she said a clear yes twice and the agent, not knowing why nothing was saved, said its own wording twice."""
    r = answer(phone, order, "إي، صح.", said="للتأكيد: ثلاثة خلاص بالكيلو، السعر ٣٥ درهم للواحد. صح؟")
    assert r["saved"] is False and r["why"] == "read_back_not_word_for_word" and "NOTHING IS SAVED YET" in r["next"] and "EXACTLY" in r["next"]
    assert "why" not in answer(phone, order, "امممم") and orders.get(order)["status"] == "waiting"  # her words were the reason: the usual answer


def test_every_word_is_on_one_side_only():
    assert heard.YES & heard.NOT_YES == set() and heard.CAN - heard.NOT_YES == heard.CAN


# ---------- found by the security review of this change ----------

@pytest.mark.parametrize("said", ["Yes, I can't hear you.", "Yes, I cannot refuse it.", "Yes, I can't understand.", "إي ما أقدر أسمعك.", "إي ما أقدر أرفض."])
def test_i_cannot_with_something_else_is_not_her_no(said):
    assert not heard.clear_yes(said, {2.0, 35.0}, "declined", frozenset({"khalas"}), 2.0)


@pytest.mark.parametrize("said", ["Yes, I can't do it.", "Yes, sorry, I cannot.", "إي، ما أقدر عليه.", "إي والله ما أقدر.", "إي، صح.", "Yes, that's right."])
def test_i_cannot_alone_repeats_her_no(said):
    assert heard.clear_yes(said, {2.0, 35.0}, "declined", frozenset({"khalas"}), 2.0)


def test_only_beside_the_price_is_not_the_amount():
    read = frozenset(heard.words("To confirm: Khalas dates, 1 kg box. Amount: 2. Price: 5 dirhams each. Is that right?"))
    assert heard.clear_yes("Yes, only two.", {2.0, 5.0}, "changed", read, 2.0) and heard.clear_yes("إي، ثنتين بس.", {2.0, 5.0}, "changed", read, 2.0)
    assert not heard.clear_yes("Yes, only five.", {2.0, 5.0}, "changed", read, 2.0) and not heard.clear_yes("إي، خمسة بس.", {2.0, 5.0}, "changed", read, 2.0)
