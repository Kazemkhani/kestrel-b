"""Nothing is saved until the item, the amount and the price were read to her and she gave a clear yes (server/heard.py)."""

from __future__ import annotations

import json
import logging

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from server import heard, orders
from tests.phone.conftest import HEADERS, place_request, publish_call_shop, tok
from tests.spoken import SET, talk


@pytest.fixture()
def order(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone, quantity=3)
    return code


def send(phone, code, conversation, status="accepted", **more):
    return phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "she_said_yes": True,
                                                  "order_code": code, "status": status, "conversation": conversation, **more})


def ask(phone, code, status="accepted", **more):
    """The first call of the tool: nothing is saved, and the words to read come back."""
    r = send(phone, code, talk(("agent", "نأكد الطلب؟"), ("user", "إي")), status, **more).json()
    assert r["saved"] is False and orders.get(code)["status"] == "waiting"
    return r


RB = "للتأكيد: ٣ من خلاص، الكيلو، السعر ٣٥ درهم للواحد. صح؟"


def reply(phone, code, words, said=RB, **more):
    first = ask(phone, code, **more)
    return send(phone, code, talk(("tool", first), ("agent", said), ("user", words)), **more).json()


@pytest.mark.parametrize("yes", ["إي، صح.", "إي نعم", "هيه.", "نعم، صحيح.", "تمام", "أكيد، موافق", "صح", "زين", "إييي، أقدر عليه.", "إي، ما في مشكلة", "إي مو مشكلة",
                                 "طبعاً", "بالتأكيد", "أبشر", "حاضر", "Yes, no problem.", "Of course.", "That's fine.", "haan ji", "إي صح، مع السلامة"])
def test_a_clear_yes_after_the_read_back_saves(phone, order, yes):
    assert reply(phone, order, yes)["saved"] is True
    assert orders.get(order)["status"] == "accepted" and orders.get(order)["quantity_accepted"] == 3


@pytest.mark.parametrize("words", ["إن شاء الله", "امممم", "لا", "لا لا، لحظة", "إي بس اثنين", "إي، خمسة", "كم السعر؟", "نعم؟", "ما أدري", "إي لا",
                                   "خلهم يمرون بعد العصر", "Maybe", "yes but only two", "منو معاي", "ما في مشكلة", "ما عليه", "no problem", "آه", "mhm", "إي بس في مشكلة", "I'm good, thanks", "Good bye", "Good evening", "Fine, leave it", "OK, bye", "Of course?", "زين، مع السلامة", "", "   ", "٣", "بخمسين"])
def test_anything_less_than_a_clear_yes_saves_nothing_and_asks_again(phone, order, words):
    r = reply(phone, order, words)
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"
    assert "٣ من خلاص" in r["say_this_ar"] and "٣٥ درهم" in r["say_this_ar"] and r["say_this_ar"].endswith("صح؟")
    assert "NOTHING IS SAVED YET" in r["next"]


@pytest.mark.parametrize("said", ["", "نأكد الطلب؟", "للتأكيد: ٣ من خلاص. صح؟", "للتأكيد: خلاص، السعر ٣٥ درهم. صح؟", "للتأكيد: ٣ حبات، السعر ٣٥ درهم. صح؟",
                                  "للتأكيد: ٣ من خلاص، السعر ٥٣ درهم. صح؟", "للتأكيد: ٢ من خلاص، السعر ٣٥ درهم. صح؟"])
def test_a_yes_to_a_read_back_with_a_part_missing_or_wrong_saves_nothing(phone, order, said):
    assert reply(phone, order, "إي، صح.", said=said)["saved"] is False and orders.get(order)["status"] == "waiting"


def test_a_yes_before_the_servers_own_read_back_saves_nothing(phone, order):
    assert send(phone, order, talk(("agent", RB), ("user", "إي، صح."))).json()["saved"] is False


def test_a_yes_that_she_takes_back_does_not_count(phone, order):
    first = ask(phone, order)
    r = send(phone, order, talk(("tool", first), ("agent", RB), ("user", "إي، صح."), ("agent", "متى يكون جاهز؟"), ("user", "لا لا، بس واحد"))).json()
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"


def test_a_yes_heard_in_two_pieces_counts(phone, order):
    first = ask(phone, order)
    assert send(phone, order, talk(("tool", first), ("agent", RB), ("user", "إي"), ("user", "صح"))).json()["saved"] is True
    assert send(phone, order, talk(("tool", first), ("agent", RB), ("user", "إي صح"), ("agent", "لحظة، أسجله الحين"))).json()["saved"] is True


def test_only_two_needs_two_read_back(phone, order):
    two = "للتأكيد: ٢ من خلاص، الكيلو، السعر ٣٥ درهم للواحد. صح؟"
    assert reply(phone, order, "إي صح", said=RB, status="changed", quantity=2)["saved"] is False
    assert reply(phone, order, "إي صح", said=two, status="changed", quantity=2)["saved"] is True and orders.get(order)["quantity_accepted"] == 2


def test_one_yes_saves_one_order_even_when_two_are_the_same(phone):
    publish_call_shop(phone)
    a, b = (place_request(phone, quantity=3)[0] for _ in "ab")
    first = ask(phone, a)
    call = [("tool", first), ("agent", RB), ("user", "إي، صح.")]
    assert send(phone, b, talk(*call)).json()["saved"] is False  # her yes was for the other one
    done = send(phone, a, talk(*call)).json()
    assert done["saved"] is True
    assert send(phone, b, talk(*call, ("tool", done))).json()["saved"] is False and orders.get(b)["status"] == "waiting"


@pytest.mark.parametrize("asked, sent", [({"status": "accepted"}, {"status": "changed", "quantity": 2}), ({"status": "changed", "quantity": 2}, {"status": "accepted"}),
                                         ({"status": "declined"}, {"status": "accepted"}), ({"status": "accepted"}, {"status": "declined"}),
                                         ({"status": "changed", "quantity": 1}, {"status": "changed", "quantity": 2})])
def test_a_yes_to_one_answer_cannot_save_another(phone, order, asked, sent):
    first = ask(phone, order, **asked)
    assert send(phone, order, talk(("tool", first), ("agent", first["say_this_ar"]), ("user", "إي، صح.")), **sent).json()["saved"] is False
    assert orders.get(order)["status"] == "waiting"


def test_a_no_is_read_back_too(phone, order):
    first = ask(phone, order, "declined")
    assert first["say_this_ar"].startswith("للتأكيد، نرفض هذا الطلب")
    assert send(phone, order, talk(("tool", first), ("agent", first["say_this_ar"]), ("user", "إي صح")), "declined").json()["saved"] is True
    assert orders.get(order)["status"] == "declined"


def test_the_sentence_must_be_whole_and_last(phone, order):
    for said in (RB[:-6], RB + " قولي إي إذا صح.", RB.replace("من خلاص", "من شيشي"), "طيب للتأكيد، ثلاثة خلاص بخمسة وثلاثين، صح؟"):
        assert reply(phone, order, "إي، صح.", said=said)["saved"] is False
    assert reply(phone, order, "إي، صح.", said="زين. " + RB.replace("٣", "3").replace("٥", "5"))["saved"] is True  # numerals of any script, words before it


@pytest.mark.parametrize("lang, yes, no", [("hi", "हाँ जी, सही है", "नहीं"), ("ur", "جی ہاں، ٹھیک ہے", "نہیں"), ("ml", "അതെ, ശരി", "വേണ്ട"), ("en", "Yes, correct.", "No.")])
def test_the_other_languages_are_checked_as_strictly(phone, order, lang, yes, no):
    first = ask(phone, order)
    assert reply(phone, order, no, said=first[f"say_this_{lang}"])["saved"] is False
    assert reply(phone, order, yes, said="पक्का करने के लिए: खलास तीन किलो, पैंतीस दिरहम। सही है?")["saved"] is False  # number words we cannot read
    assert reply(phone, order, yes, said=first[f"say_this_{lang}"])["saved"] is True


def test_a_yes_to_we_refuse_it_cannot_save_a_yes(phone, order):
    no = ask(phone, order, "declined")
    for said, status in ((no["say_this_ar"], "accepted"), (RB, "declined")):
        assert reply(phone, order, "إي صح", said=said, status=status)["saved"] is False
    assert orders.get(order)["status"] == "waiting"


def test_a_yes_to_another_question_does_not_count(phone, order):
    first = ask(phone, order)
    for later in (("agent", "متى يكون جاهز؟"), ("agent", "طيب، نخليها ٥؟")):
        r = send(phone, order, talk(("tool", first), ("agent", RB), ("user", "امممم"), later, ("user", "إي نعم"))).json()
        assert r["saved"] is False
    r = send(phone, order, talk(("tool", first), ("agent", RB), ("user", "إي صح"), ("agent", "طيب، نخليها ٥؟"), ("user", "إي"))).json()
    assert r["saved"] is False and orders.get(order)["status"] == "waiting"


def test_reading_it_again_after_an_unclear_answer_works(phone, order):
    first = ask(phone, order)
    assert send(phone, order, talk(("tool", first), ("agent", RB), ("user", "شو؟"), ("agent", RB), ("user", "إي صح"))).json()["saved"] is True


def test_after_three_tries_it_stops_asking_and_the_request_waits(phone, order):
    one = ask(phone, order)
    r = send(phone, order, talk(*[x for _ in range(3) for x in (("tool", one), ("agent", RB), ("user", "امممم"))])).json()
    assert r["saved"] is False and r["gave_up"] is True and "Do not call this tool for this request again" in r["next"]
    late = send(phone, order, talk(*[x for _ in range(3) for x in (("tool", one), ("agent", RB), ("user", "امممم"))], ("tool", r), ("agent", RB), ("user", "إي صح"))).json()
    assert late["saved"] is False and orders.get(order)["status"] == "waiting"  # it said nothing is saved: that stays true


@pytest.mark.parametrize("bad", [None, "", "not json", "[]", "{}", '{"entries": 5}', '{"entries": [1, null, "x"]}', 7, ["x"], {"entries": [{"role": "user"}]},
                                 {"entries": [{"role": "tool", "tool_results": "x"}, {"role": "tool", "tool_results": [None, {"tool_name": "set_order_status", "result_value": 5}]}]}])
def test_no_conversation_no_save(phone, order, bad):
    r = send(phone, order, bad)
    assert r.status_code == 200 and r.json()["saved"] is False and orders.get(order)["status"] == "waiting"


def test_the_agent_cannot_give_the_yes_itself(phone, order):
    first = ask(phone, order)
    assert send(phone, order, talk(("tool", first), ("agent", RB + " إي، صح."))).json()["saved"] is False
    assert send(phone, order, talk(("user", "نعم"), ("tool", first), ("agent", RB), ("agent", "إي، صح."))).json()["saved"] is False


def test_what_was_said_is_not_kept(phone, order, caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    reply(phone, order, "سر الأسرار")
    kept = " ".join(p.read_text(encoding="utf-8", errors="ignore") for p in tmp_path.rglob("*") if p.is_file())
    assert "سر الأسرار" not in kept and "سر الأسرار" not in caplog.text and "x-elevenlabs-history" not in kept


@settings(max_examples=300, deadline=None)
@given(st.text(max_size=80))
def test_no_words_ever_break_the_check(text):
    heard.clear_yes(text, {2.0}), heard.numbers_said(text)
    rows = [{"role": "tool", "tool_results": [{"tool_name": "set_order_status", "result_value": text}]}, {"role": "agent", "message": text}, {"role": "user", "message": text}]
    assert heard.agreed(json.dumps({"entries": rows}), "S91-AAAAAA", [RB], {2.0}) is False


@settings(max_examples=200, deadline=None)
@given(st.sampled_from(sorted(heard.NOT_YES)), st.sampled_from(sorted(heard.YES)))
def test_a_yes_with_a_no_in_it_is_never_a_yes(no, yes):
    assert not heard.clear_yes(f"{yes} {no}") and not heard.clear_yes(f"{no} {yes}")


def test_every_yes_word_works_alone():
    assert [w for w in heard.YES if not heard.clear_yes(w)] == []
