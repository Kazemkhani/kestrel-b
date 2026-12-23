"""Each test here fails on a small deliberate fault that the other tests did not notice (mutmut, 23 Dec 2026)."""
from __future__ import annotations

import json
from datetime import timedelta

import pytest

from server import agent_tools, calls, catalogue, events, orders, private_store, ratelimit, registry
from tests.phone.conftest import HEADERS, place_request, publish_call_shop, shop_call, tok

SET = "/api/agent/tools/set_order_status"
LIVE = ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID")


def answer(phone, code, status, **over):
    return phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True,
                                                  "she_said_yes": True, "order_code": code, "status": status, **over})


def stored(code, **over):
    """One waiting request written straight to the store."""
    r = {"order_code": code, "seller_code": "S-91", "sticker": "091", "product_id": "khalas", "product_names": {"ar": "خلاص"},
         "unit_label": {}, "price_value": 35.0, "quantity": 3, "quantity_accepted": None, "deliver_to": "liwa", "status": "waiting",
         "created_at": orders.now_iso(), "seq": 1, "visitor": "a" * 16, "history": [], **over}
    private_store.put(f"orders/{code}.json", r)
    return r


@pytest.mark.parametrize("yes,switch", [(True, None), (False, "1")])
def test_a_paid_call_needs_both_the_yes_and_the_live_switch(phone, monkeypatch, yes, switch):
    """`or` changed to `and` in place() survived: with the keys set, either one alone would ring her."""
    sent = []
    monkeypatch.setattr(calls, "send", lambda body: sent.append(body) or {"success": True})
    for name in LIVE:
        monkeypatch.setenv(name, "test-value")
    monkeypatch.delenv("SILAH_CALLS_LIVE", raising=False)
    if switch:
        monkeypatch.setenv("SILAH_CALLS_LIVE", switch)
    assert calls.place("S-91", yes=yes)[0] is False and sent == []


def test_a_refused_call_is_reported_and_not_noted(phone, monkeypatch):
    monkeypatch.setattr(calls, "send", lambda body: {"success": False})
    monkeypatch.setenv("SILAH_CALLS_LIVE", "1")
    for name in LIVE:
        monkeypatch.setenv(name, "test-value")
    assert calls.place("S-91", yes=True)[0] is False
    assert private_store.get("calls/S-91.json") is None


def test_three_calls_a_day_is_the_most_and_one_capped_seller_never_hides_the_next(phone):
    """The daily cap, and `continue` changed to `break`, both survived."""
    now = orders.clock().replace(hour=15, minute=0, second=0, microsecond=0)
    stored("S91-222222", created_at=(now - timedelta(minutes=5)).isoformat())
    stored("S92-222222", seller_code="S-92", created_at=(now - timedelta(minutes=5)).isoformat())
    for h in (9, 11, 13):
        calls.note_call("S-91", now.replace(hour=h))
    assert [d["seller_code"] for d in calls.due(now)] == ["S-92"]


@pytest.mark.parametrize("status,said,not_said", [("accepted", "We will tell the buyer", "politely"), ("declined", "politely", "Noted")])
def test_what_she_hears_matches_what_she_answered(phone, status, said, not_said):
    """Swapping the yes and no sentences survived: she would say yes and hear a refusal."""
    stored("S91-222222")
    heard = answer(phone, "S91-222222", status).json()["say_this_en"]
    assert said in heard and not_said not in heard


def test_only_one_of_three_can_be_accepted_and_the_time_is_kept(phone):
    stored("S91-222222")
    assert answer(phone, "S91-222222", "changed", quantity="1").status_code == 200
    r = orders.get("S91-222222")
    assert r["quantity_accepted"] == 1 and r["answered_at"] and [h["step"] for h in r["history"]] == ["changed"]


def test_the_tool_reads_at_most_ten_and_shares_them_between_buyers(phone):
    """Dropping the limit in the tool, and dropping the per-visitor sharing, both survived."""
    codes = ["S91-2222" + a + b for a in "2345" for b in "2345"]
    for i, c in enumerate(codes[:14]):
        stored(c, seq=100 + i)
    stored("S91-ZZZZZZ", visitor="b" * 16, seq=1)  # the older request of another buyer
    got = phone.get(f"/api/agent/tools/get_seller_orders?lang=en&call_token={tok('S-91', 'orders')}", headers=HEADERS).json()
    assert got["count"] == 10 and "S91-ZZZZZZ" in [o["order_code"] for o in got["orders"]]
    assert got["orders"][0]["say_this"].startswith("Request 1:")


def test_each_buyer_has_a_quota_of_their_own():
    """Keying every quota on None survived: three orders by one buyer would stop everyone."""
    ratelimit.reset()
    for _ in range(ratelimit.ORDER_VISITOR_PER_MINUTE):
        assert ratelimit.reserve_order("S-91", "a" * 16) is None
    assert ratelimit.reserve_order("S-91", "a" * 16) == "visitor_limit"
    assert ratelimit.reserve_order("S-91", "b" * 16) is None
    for _ in range(ratelimit.MINTS_PER_MINUTE):
        ratelimit.allow_mint("203.0.113.5")
    assert not ratelimit.allow_mint("203.0.113.5") and ratelimit.allow_mint("203.0.113.6")
    ratelimit.reset()


def test_opening_another_sellers_shop_does_not_count_as_opening_hers(phone):
    old = orders.clock() - timedelta(hours=2)
    events.record("scan", "092", "S-92", visitor="a" * 16, now=old)
    assert orders.viewed_shop("a" * 16, "S-91") is None
    assert orders.viewed_shop("a" * 16, "S-92") is not None


def test_her_words_in_an_old_draft_are_deleted_after_30_days(phone):
    """No test ever ran the draft half of purge(): 22 mutants there survived. Her words are in that file."""
    phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS)
    assert orders.purge() == 0 and private_store.get("drafts/S-91.json")
    assert orders.purge(orders.clock() + timedelta(days=30, minutes=1)) == 1
    assert private_store.get("drafts/S-91.json") is None


def test_the_shop_carries_the_name_unit_and_kind_she_said(phone):
    """Dropping her stall name, unit or stall kind on the phone path survived."""
    publish_call_shop(phone)
    entry = catalogue.seller("S-91")
    assert entry["stall_name"]["ar"] == "تمور الواحة" and entry["stall_kind"] == "dates"
    assert [p["unit_label"]["ar"] for p in entry["products"]] == ["الكيلو", "العلبة"]


def test_an_english_speaking_seller_hears_an_english_read_back(phone):
    body = phone.post("/api/agent/tools/create_draft_shop", json=shop_call(lang="en"), headers=HEADERS).json()
    assert body["read_back"].startswith("To confirm before publishing")
