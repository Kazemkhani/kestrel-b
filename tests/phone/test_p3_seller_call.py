"""P3: the seller's call. get_seller_orders reads her waiting requests (no buyer name or number);
set_order_status records her own answer once; only her yes makes a request accepted. The daily call trigger
lists who is due and never places a call without --yes, SILAH_CALLS_LIVE=1 and Amir's yes."""

from __future__ import annotations

from datetime import timedelta

from server import calls, orders

from tests.phone.conftest import HEADERS, TEST_NUMBER, place_request, publish_call_shop, tok

GET = "/api/agent/tools/get_seller_orders?lang="
SET = "/api/agent/tools/set_order_status"


def two_requests(phone):
    publish_call_shop(phone)
    a, _ = place_request(phone, quantity=3)
    b, _ = place_request(phone, product="date-syrup", quantity=4)
    return a, b


def test_the_call_reads_two_requests_without_any_buyer_detail(phone):
    a, b = two_requests(phone)
    r = phone.get(GET + "ar&call_token=" + tok("S-91", "orders"), headers=HEADERS)
    body = r.json()
    assert r.status_code == 200 and body["count"] == 2 and [o["order_code"] for o in body["orders"]] == [a, b]
    assert "٣" in body["orders"][0]["say_this"] and "خلاص" in body["orders"][0]["say_this"]
    assert "Test Buyer" not in r.text and "5550000009" not in r.text
    en = phone.get(GET + "en&call_token=" + tok("S-91", "orders"), headers=HEADERS).json()
    assert en["say_first"] == "You have 2 new requests waiting for your answer."
    assert "35 dirhams each" in en["orders"][0]["say_this"]


def test_her_spoken_answers_change_the_status(phone):
    a, b = two_requests(phone)
    r1 = phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "accepted",
                                               "she_said_yes": True, "runner_wanted": False})
    r2 = phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": b, "status": "changed",
                                               "quantity": 2, "she_said_yes": True})
    assert r1.status_code == 200 and r2.status_code == 200
    assert orders.get(a)["status"] == "accepted" and orders.get(a)["quantity_accepted"] == 3
    assert orders.get(b)["status"] == "changed" and orders.get(b)["quantity_accepted"] == 2
    assert phone.get(GET + "en&call_token=" + tok("S-91", "orders"), headers=HEADERS).json()["count"] == 0
    assert "The seller said yes." in phone.get(f"/o/{a}?lang=en").text
    assert "The seller can make 2 of your 4." in phone.get(f"/o/{b}?lang=en").text


def test_accepted_needs_her_own_yes(phone):
    a, _ = two_requests(phone)
    r = phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "accepted"})
    assert r.status_code == 400 and orders.get(a)["status"] == "waiting"


def test_a_no_declines_politely(phone):
    a, _ = two_requests(phone)
    r = phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "declined"})
    assert r.status_code == 200 and orders.get(a)["status"] == "declined"
    page = phone.get(f"/o/{a}?lang=en").text
    assert "The seller cannot make this one." in page and 'http-equiv="refresh"' not in page


def test_an_answer_is_given_once_and_only_for_her_own_requests(phone):
    a, _ = two_requests(phone)
    ok = {"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "declined"}
    assert phone.post(SET, headers=HEADERS, json=ok).status_code == 200
    assert phone.post(SET, headers=HEADERS, json=dict(ok, status="accepted", she_said_yes=True)).status_code == 409
    assert phone.post(SET, headers=HEADERS, json=dict(ok, call_token=tok("S-92", "orders"))).status_code == 404


def test_only_2_must_be_fewer_than_asked(phone):
    a, _ = two_requests(phone)
    r = phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "changed",
                                              "quantity": 3, "she_said_yes": True})
    assert r.status_code == 400 and orders.get(a)["status"] == "waiting"


def test_a_tool_without_the_key_changes_nothing(phone):
    a, _ = two_requests(phone)
    r = phone.post(SET, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": a, "status": "accepted", "she_said_yes": True})
    assert r.status_code == 401 and orders.get(a)["status"] == "waiting"


def test_a_new_request_makes_her_due_a_call_within_the_hour(phone):
    two_requests(phone)
    due = calls.due()
    assert due == [{"seller_code": "S-91", "reason": "new_request", "waiting": 2}]
    r = phone.get("/api/agent/calls/due", headers=HEADERS)
    assert r.json()["due"][0]["seller_code"] == "S-91" and TEST_NUMBER not in r.text
    calls.note_call("S-91")
    assert calls.due() == []  # just called


def test_the_daily_call_comes_at_her_time(phone):
    two_requests(phone)
    later = orders.clock() + timedelta(hours=3)
    morning = later.replace(hour=7, minute=0) + timedelta(days=1)
    assert calls.due(morning) == []  # before 08:00, nothing new in the last hour
    assert calls.due(morning.replace(hour=8, minute=5))[0]["reason"] == "daily"


def test_placing_a_call_needs_yes_and_the_live_switch_and_never_prints_her_number(phone, monkeypatch):
    sent = []
    monkeypatch.setattr(calls, "send", lambda body: sent.append(body) or {"success": True, "conversation_id": "c1"})
    ok, msg = calls.place("S-91", yes=False)
    assert not ok and "NOT SENT" in msg and TEST_NUMBER not in msg and not sent
    ok, msg = calls.place("S-91", yes=True)
    assert not ok and not sent  # SILAH_CALLS_LIVE is not 1
    monkeypatch.setenv("SILAH_CALLS_LIVE", "1")
    for name in ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID"):
        monkeypatch.setenv(name, "test-value")
    ok, msg = calls.place("S-91", yes=True)
    assert ok and TEST_NUMBER not in msg and len(sent) == 1
    assert sent[0]["to_number"] == TEST_NUMBER
    dyn = sent[0]["conversation_initiation_client_data"]["dynamic_variables"]
    assert dyn["seller_code"] == "S-91" and dyn["call_purpose"] == "orders"
    from server import call_token

    assert call_token.verify(dyn["call_token"], ("orders",)) == "S-91"
    assert calls.place("S-92", yes=True)[0] is False  # no call number in the registry


def test_a_seller_who_asked_to_stop_is_never_due_and_cannot_be_called(phone, monkeypatch, capsys):
    """The agent tells her "Silah will not call again": after the team's one command, the server holds to it."""
    two_requests(phone)
    sent = []
    monkeypatch.setattr(calls, "send", lambda body: sent.append(body) or {"success": True})
    monkeypatch.setenv("SILAH_CALLS_LIVE", "1")
    for name in ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID"):
        monkeypatch.setenv(name, "test-value")
    assert [d["seller_code"] for d in calls.due()] == ["S-91"]
    assert calls.main(["stop", "--seller", "S-91"]) == 0 and "STOP OK S-91" in capsys.readouterr().out
    assert calls.due() == []
    ok, msg = calls.place("S-91", yes=True)
    assert not ok and "asked not to be called again" in msg and not sent
    calls.note_call("S-91")  # a later note keeps her answer
    assert calls.due() == [] and calls.place("S-91", yes=True)[0] is False
    assert calls.main(["stop", "--seller", "../x"]) == 1


def test_a_shop_token_or_no_token_cannot_answer_for_her(phone):
    a, _ = two_requests(phone)
    body = {"order_code": a, "status": "accepted", "she_said_yes": True}
    assert phone.post(SET, headers=HEADERS, json=dict(body, call_token=tok("S-91", "shop"))).status_code == 403
    assert phone.post(SET, headers=HEADERS, json=dict(body, seller_code="S-91")).status_code == 403
    assert phone.get(GET + "en", headers=HEADERS).status_code == 403
    assert orders.get(a)["status"] == "waiting"
