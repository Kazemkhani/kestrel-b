"""An order starts her call by itself (server/calls.py watch): once, in her waking hours, within her limits, and only
for the sellers named to it. No test here ever reaches ElevenLabs."""

from __future__ import annotations

import io
import urllib.error
from datetime import timedelta

import pytest

from server import calls, orders, private_store
from tests.phone.conftest import TEST_NUMBER, place_request, publish_call_shop


@pytest.fixture()
def rung(phone, monkeypatch):
    """Everything set for real calls, but the one place a call leaves is replaced. Three in the afternoon."""
    sent = []
    monkeypatch.setattr(calls, "send", lambda body: sent.append(body) or {"success": True, "conversation_id": "c1"})
    monkeypatch.setenv("SILAH_CALLS_LIVE", "1")
    for name in ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID"):
        monkeypatch.setenv(name, "test-value")
    at(monkeypatch, 15)
    publish_call_shop(phone)
    return sent


def at(monkeypatch, hour, minute=0, days=0):
    now = orders.datetime.now(orders.UAE).replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=days)
    monkeypatch.setattr(orders, "clock", lambda: now)

    class At(orders.datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz)

    monkeypatch.setattr(calls, "datetime", At)
    return now


def look(rounds=1, sellers=("S-91",), yes=True):
    said = []
    calls.watch(list(sellers), yes=yes, rounds=rounds, sleep=lambda s: None, say=said.append)
    return said


def order(phone, now, code="S91-222222", seller="S-91", minutes_ago=0):
    private_store.put(f"orders/{code}.json", {
        "order_code": code, "seller_code": seller, "product_id": "khalas", "product_names": {"ar": "خلاص"}, "unit_label": {},
        "price_value": 35.0, "quantity": 2, "status": "waiting", "seq": 1, "visitor": "a" * 16, "history": [],
        "created_at": (now - timedelta(minutes=minutes_ago)).isoformat()})


def test_an_order_from_the_form_rings_her_once_with_no_buyer_detail(phone, rung, monkeypatch):
    assert look() == [] and rung == []  # no order, no call
    monkeypatch.setattr(orders, "clock", lambda: orders.datetime.now(orders.UAE))  # the form checks her shop was opened first
    code, reply = place_request(phone)
    assert reply.status_code == 303
    at(monkeypatch, 15, days=1)
    said = look(rounds=4)
    assert len(rung) == 1 and rung[0]["to_number"] == TEST_NUMBER
    assert rung[0]["conversation_initiation_client_data"]["dynamic_variables"]["call_purpose"] == "orders"
    assert len(said) == 1 and "CALL OK" in said[0] and TEST_NUMBER not in said[0]
    assert "Test Buyer" not in str(rung) and "5550000009" not in str(rung)
    assert orders.get(code)["status"] == "waiting"  # a call is never a yes


def test_nothing_rings_until_both_switches_are_on(phone, rung, monkeypatch):
    order(phone, orders.clock())
    assert "CALL NOT SENT" in look(yes=False)[0]
    monkeypatch.delenv("SILAH_CALLS_LIVE")
    assert "CALL NOT SENT" in look()[0]
    assert rung == [] and private_store.get("calls/S-91.json") is None


def test_only_the_named_sellers_are_ever_called(phone, rung):
    order(phone, orders.clock())
    assert look(sellers=("S-90",)) == [] and rung == []


def test_a_night_order_waits_for_the_morning(phone, rung, monkeypatch):
    monkeypatch.setattr(calls.registry, "call_time_for", lambda s: None)  # she chose no daily call
    night = at(monkeypatch, 2, days=1)
    order(phone, night)
    for hour, minute in ((2, 0), (7, 59), (21, 0)):
        at(monkeypatch, hour, minute, days=1)
        assert look() == []
    at(monkeypatch, 8, days=1)
    look()
    assert len(rung) == 1


def test_an_order_inside_the_gap_is_called_about_when_the_gap_ends(phone, rung, monkeypatch):
    order(phone, orders.clock())
    look()
    now = at(monkeypatch, 15, 10)
    order(phone, now, "S91-333333")
    look()
    assert len(rung) == 1
    at(monkeypatch, 15, 46)
    look()
    assert len(rung) == 2


def test_three_calls_a_day_and_never_after_stop(phone, rung, monkeypatch):
    for hour in (9, 11, 13, 16):
        order(phone, at(monkeypatch, hour), f"S91-{str(hour % 7 + 2) * 6}")
        look()
    assert len(rung) == 3
    at(monkeypatch, 9, days=1)
    calls.stop("S-91")
    look()
    assert len(rung) == 3


def test_two_watchers_ring_her_once(phone, rung):
    order(phone, orders.clock())
    assert calls.place("S-91", yes=True, claim=True)[0] is True
    assert calls.place("S-91", yes=True, claim=True)[0] is False
    assert len(rung) == 1


def test_a_claim_alone_stops_the_second_watcher(phone, rung):
    """The other watcher is still waiting for ElevenLabs to answer: its call is not in the log yet."""
    assert calls._claim("S-91") is True
    assert calls.place("S-91", yes=True, claim=True)[0] is False and rung == []


@pytest.mark.parametrize("fault,kept", [
    (urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO()), False),
    (urllib.error.HTTPError("u", 502, "maybe", {}, io.BytesIO()), True),
    (TimeoutError(), True),
])
def test_a_call_that_may_have_rung_is_not_repeated_and_never_shown_as_made(phone, rung, monkeypatch, fault, kept):
    order(phone, orders.clock())

    def fail(body):
        rung.append(body)
        raise fault

    monkeypatch.setattr(calls, "send", fail)
    assert "CALL FAIL" in look(rounds=5)[0] and len(rung) == 1  # not tried again every five seconds
    record = private_store.get("calls/S-91.json")
    assert record["calls"] == [] and ("claimed_at" in record) is kept
    assert calls.last_call_for({"seller_code": "S-91", "created_at": "2020-01-01"}) is None


def test_a_storage_fault_is_said_and_the_watch_goes_on(phone, rung, monkeypatch):
    order(phone, orders.clock())
    real, faults = orders.all_orders, [1]

    def flaky(seller=None):
        if faults:
            faults.pop()
            raise private_store.StoreUnavailable("busy")
        return real(seller)

    monkeypatch.setattr(orders, "all_orders", flaky)
    said = look(rounds=2)
    assert "trying again" in said[0] and "CALL OK" in said[1] and len(rung) == 1


def test_the_command_refuses_a_bad_seller_and_needs_one(phone, capsys):
    assert calls.main(["watch", "--seller", "everyone"]) == 1
    with pytest.raises(SystemExit):
        calls.main(["watch"])
