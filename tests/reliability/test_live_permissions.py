"""The phone line on the ONLINE storage paths, with the roles the live service account held on 23 Dec 2026 and with the
roles it needs (docs/DEPLOY.md, "Open")."""

from __future__ import annotations

import pytest

from server import catalogue, events, orders, private_store
from tests.phone.conftest import HEADERS, place_request, publish_call_shop, shop_call, tok
from tests.reliability.conftest import EVENTS, LIVE_ROLES, NEEDED_ROLES, PRIVATE, forget

DRAFT = "/api/agent/tools/create_draft_shop"


def test_the_whole_flow_runs_on_the_bucket_with_the_needed_roles(online):
    phone, world = online(NEEDED_ROLES)
    publish_call_shop(phone)
    assert world.names(PRIVATE, "drafts/") == []  # her words are not kept after publishing
    assert world.json(PRIVATE, "catalogue/S-91.json")["seller_code"] == "S-91"
    code, r = place_request(phone)
    assert r.status_code == 303, r.text
    r = phone.post("/api/agent/tools/set_order_status", headers=HEADERS, json={
        "call_token": tok("S-91", "orders"), "speaking_with_seller": True, "she_said_yes": True,
        "order_code": code, "status": "changed", "quantity": 2, "runner_wanted": True})
    assert r.status_code == 200 and world.json(PRIVATE, f"orders/{code}.json")["quantity_accepted"] == 2
    assert orders.runner_step(runner="R-00", code=code, step="picked_up")["picked_up_at"]
    forget()  # a new process knows only what was stored
    assert orders.stage(orders.get(code)) == "picked_up" and phone.get("/s/091").status_code == 200


def test_with_the_roles_of_23_december_nothing_is_ever_called_saved(online, caplog):
    """The service could read the private bucket and not write to it. The agent must hear that, and the log must say it."""
    phone, world = online(LIVE_ROLES)
    r = phone.post(DRAFT, json=shop_call(), headers=HEADERS)
    assert r.status_code == 503 and r.json()["ok"] is False and "read_back" not in r.json()
    assert world.names(PRIVATE) == ["registry.json"]
    assert "private store: write failed (Forbidden)" in caplog.text
    assert "خلاص" not in caplog.text and "S-91" not in caplog.text


def test_with_only_the_right_to_create_a_second_draft_and_an_answer_are_refused_not_lost(online):
    """Storage Object Creator is not enough: replacing a file also needs the right to delete."""
    phone, world = online(NEEDED_ROLES)
    publish_call_shop(phone)
    code, _ = place_request(phone)
    world.roles[PRIVATE] = "objectViewer"
    with pytest.raises(private_store.StoreUnavailable):
        orders.answer(seller_code="S-91", code=code, status="accepted")
    assert world.json(PRIVATE, f"orders/{code}.json")["status"] == "waiting"


def test_events_can_be_written_with_the_right_to_create_alone(online):
    phone, world = online(LIVE_ROLES)
    phone.get("/s/000")
    events.flush()
    assert len(world.names(EVENTS)) == 1 and events.write_failures()["write"] == 0
    assert len(events.all_events()) == 1  # it cannot list them, so it answers from memory


def test_an_event_whose_reply_was_lost_is_stored_once_and_not_a_failure(online):
    phone, world = online(LIVE_ROLES)
    world.lose_replies = 1
    assert events.record("scan", "091", "S-91", visitor="a" * 16)
    events.flush()
    assert len(world.names(EVENTS)) == 1 and events.write_failures()["write"] == 0


def test_counts_survive_a_restart_once_events_can_be_listed(online):
    phone, world = online(NEEDED_ROLES)
    events.record("scan", "091", "S-91", visitor="a" * 16)
    forget()
    assert [e["visitor"] for e in events.all_events()] == ["a" * 16]


def test_a_file_that_is_not_there_costs_one_request_and_is_not_a_fault(online):
    _, world = online(NEEDED_ROLES)
    assert private_store.read("orders/S91-222222.json") == (None, 0)
    assert world.calls["get"] == 1 and catalogue.read_now("S-91") == (None, 0)
