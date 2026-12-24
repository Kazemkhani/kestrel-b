"""Nothing is saved until the item, the amount and the price were read to her and she gave a clear yes (server/heard.py)."""

from __future__ import annotations

import json
import logging

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from server import heard, orders
from tests.phone.conftest import HEADERS, place_request, publish_call_shop, tok
from tests.spoken import SET, read_back, talk


@pytest.fixture()
def order(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone, quantity=3)
    return code


def send(phone, code, conversation, status="accepted", **more):
    return phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "she_said_yes": True,
                                                  "order_code": code, "status": status, "conversation": conversation, **more})


RB = "للتأكيد: ٣ من خلاص، الكيلو، السعر ٣٥ درهم للواحد. صح؟"


@pytest.mark.parametrize("yes", ["إي، صح.", "إي نعم", "هيه.", "نعم، صحيح.", "تمام", "أكيد، موافق", "صح", "زين", "إييي، أقدر عليه."])
def test_a_clear_yes_after_the_read_back_saves(phone, order, yes):
    r = send(phone, order, talk(("agent", RB), ("user", yes))).json()
    assert r["saved"] is True and orders.get(order)["status"] == "accepted" and orders.get(order)["quantity_accepted"] == 3


@pytest.mark.parametrize("words", ["إن شاء الله", "امممم", "لا", "لا لا، لحظة", "إي بس اثنين", "إي، خمسة", "كم السعر؟", "نعم؟", "ما أدري", "إي لا",
                                   "خلهم يمرون بعد العصر", "Maybe", "yes but only two", "منو معاي", "", "   ", "٣", "بخمسين"])
def test_anything_less_than_a_clear_yes_saves_nothing_and_asks_again(phone, order, words):
    r = send(phone, order, talk(("agent", RB), ("user", words))).json()
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"
    assert "٣ من خلاص" in r["say_this_ar"] and "٣٥ درهم" in r["say_this_ar"] and r["say_this_ar"].endswith("صح؟")
    assert "NOTHING IS SAVED YET" in r["next"]


@pytest.mark.parametrize("said", ["نأكد الطلب؟", "للتأكيد: ٣ من خلاص. صح؟", "للتأكيد: خلاص، السعر ٣٥ درهم. صح؟", "للتأكيد: ٣ حبات، السعر ٣٥ درهم. صح؟",
                                  "للتأكيد: ٣ من خلاص، السعر ٥٣ درهم. صح؟", "للتأكيد: ٢ من خلاص، السعر ٣٥ درهم. صح؟"])
def test_a_yes_to_a_read_back_with_a_part_missing_or_wrong_saves_nothing(phone, order, said):
    assert send(phone, order, talk(("agent", said), ("user", "إي، صح."))).json()["saved"] is False
    assert orders.get(order)["status"] == "waiting"


def test_an_old_yes_does_not_count_once_she_said_something_else(phone, order):
    r = send(phone, order, talk(("agent", RB), ("user", "إي، صح."), ("agent", "متى يكون جاهز؟"), ("user", "بعد العصر"))).json()
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"


def test_only_two_needs_two_read_back(phone, order):
    first = send(phone, order, talk(("agent", RB), ("user", "عندي بس صندوقين")), "changed", quantity=2).json()
    assert first["saved"] is False and "٢ من خلاص" in first["say_this_ar"]
    second = send(phone, order, talk(("agent", RB), ("user", "عندي بس صندوقين"), ("agent", first["say_this_ar"]), ("user", "إي صح")), "changed", quantity=2).json()
    assert second["saved"] is True and orders.get(order)["quantity_accepted"] == 2


def test_a_yes_to_three_cannot_save_two(phone, order):
    assert send(phone, order, talk(("agent", RB), ("user", "إي صح")), "changed", quantity=2).json()["saved"] is False


def test_words_and_numerals_are_the_same_number(phone, order):
    said = "طيب للتأكيد، ثلاثة كيلو خلاص، والسعر خمسة وثلاثين درهم للكيلو، صح؟"
    assert send(phone, order, talk(("agent", said), ("user", "إي، صح."))).json()["saved"] is True


def test_english(phone, order):
    ok = talk(("agent", "To confirm: three of khalas, by the kilo, thirty-five dirhams each. Is that right?"), ("user", "Yes, that's right."))
    assert send(phone, order, ok).json()["saved"] is True


def test_in_hindi_the_yes_counts_only_after_our_own_read_back(phone, order):
    hindi = "पक्का करने के लिए: खलास तीन किलो, पैंतीस दिरहम। सही है?"
    alone = send(phone, order, talk(("agent", hindi), ("user", "हाँ जी"))).json()
    assert alone["saved"] is False
    assert send(phone, order, talk(("agent", hindi), ("user", "हाँ जी"), results=[alone])).json()["saved"] is True


def test_a_no_is_saved_only_when_she_said_no(phone, order):
    assert send(phone, order, talk(("agent", RB), ("user", "إي صح")), "declined").json()["saved"] is False
    assert orders.get(order)["status"] == "waiting"
    assert send(phone, order, talk(("agent", RB), ("user", "لا والله ما أقدر")), "declined").json()["saved"] is True


def test_after_three_tries_it_stops_asking_and_the_request_waits(phone, order):
    one = send(phone, order, talk(("agent", RB), ("user", "امممم"))).json()
    r = send(phone, order, talk(("agent", RB), ("user", "امممم"), results=[one, one, one])).json()
    assert r["saved"] is False and "Do not call this tool for this request again" in r["next"] and orders.get(order)["status"] == "waiting"


@pytest.mark.parametrize("bad", [None, "", "not json", "[]", "{}", '{"entries": 5}', '{"entries": [1, null, "x"]}', 7, ["x"], {"entries": [{"role": "user"}]}])
def test_no_conversation_no_save(phone, order, bad):
    r = send(phone, order, bad)
    assert r.status_code == 200 and r.json()["saved"] is False and orders.get(order)["status"] == "waiting"


def test_the_agent_cannot_give_the_yes_itself(phone, order):
    assert send(phone, order, talk(("agent", RB + " إي، صح."))).json()["saved"] is False
    assert send(phone, order, talk(("user", "نعم"), ("agent", RB), ("agent", "إي، صح."))).json()["saved"] is False


def test_what_was_said_is_not_kept(phone, order, caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    send(phone, order, talk(("agent", RB), ("user", "إي، صح. كلمة_سرية"[:7])))
    send(phone, order, talk(("agent", RB), ("user", "سر الأسرار")))
    kept = " ".join(p.read_text(encoding="utf-8", errors="ignore") for p in tmp_path.rglob("*") if p.is_file())
    assert "سر الأسرار" not in kept and "سر الأسرار" not in caplog.text and "x-elevenlabs-history" not in kept


@settings(max_examples=300, deadline=None)
@given(st.text(max_size=80))
def test_no_words_ever_break_the_check(text):
    heard.clear_yes(text, {2.0}), heard.clear_no(text), heard.numbers_said(text)
    heard.agreed(json.dumps({"entries": [{"role": "agent", "message": text}, {"role": "user", "message": text}]}), {"product_id": "x", "order_code": "S91-AAAAAA"}, 2)


@settings(max_examples=200, deadline=None)
@given(st.sampled_from(sorted(heard.NOT_YES)), st.sampled_from(sorted(heard.YES)))
def test_a_yes_with_a_no_in_it_is_never_a_yes(no, yes):
    assert not heard.clear_yes(f"{yes} {no}") and not heard.clear_yes(f"{no} {yes}")


def test_every_yes_word_works_alone():
    assert [w for w in heard.YES if not heard.clear_yes(w)] == []
    assert read_back({"product_id": "x", "price_value": 5, "product_names": {"ar": "خلاص"}}, 2).endswith("صح؟")
