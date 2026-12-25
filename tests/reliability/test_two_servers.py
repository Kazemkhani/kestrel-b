"""Two server processes at once, as during every deploy: no answer, order, call note or shop is lost.

The first tests put the other process's write exactly between this one's read and its write. The last one runs two
real servers over one bucket."""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest

from server import calls, catalogue, cloud, order, orders, private_store, stage
from tests.spoken import talk
from tests.phone.conftest import CALL, HEADERS, place_request, publish_call_shop, shop_call, tok
from tests.reliability.conftest import PRIVATE

ROOT = Path(__file__).resolve().parents[2]
PUBLISH = "/api/agent/tools/publish_shop"


def meanwhile(world, start, act):
    """Once, just before the next write to a file whose name begins with `start` is decided, another process acts."""
    def before(bucket, name):
        if name.startswith(start):
            world.before_write = None
            act(name)

    world.before_write = before


def edit(world, **changes):
    return lambda name: world.save(PRIVATE, name, dict(world.json(PRIVATE, name), **changes))


@pytest.fixture()
def order_waiting(online):
    phone, world = online()
    publish_call_shop(phone)
    code, r = place_request(phone)
    assert r.status_code == 303
    return phone, world, code


def test_an_answer_never_replaces_the_answer_another_process_has_just_stored(order_waiting):
    """In 11 of 15 tries on 23 Dec 2026 both callers were told "recorded" and one answer was gone."""
    _, world, code = order_waiting
    meanwhile(world, "orders/", edit(world, status="declined", answered_at="2026-12-23T10:00:00+04:00"))
    with pytest.raises(orders.OrderError) as refused:
        orders.answer(seller_code="S-91", code=code, status="accepted")
    assert refused.value.reason == "already_answered" and refused.value.record["status"] == "declined"
    assert world.json(PRIVATE, f"orders/{code}.json")["status"] == "declined"


def test_a_change_that_does_not_clash_is_kept_together_with_the_answer(order_waiting):
    _, world, code = order_waiting
    meanwhile(world, "orders/", edit(world, note_from_another_process="kept"))
    orders.answer(seller_code="S-91", code=code, status="accepted")
    stored = world.json(PRIVATE, f"orders/{code}.json")
    assert stored["status"] == "accepted" and stored["note_from_another_process"] == "kept"


def test_a_runners_two_taps_on_two_servers_are_one_step(order_waiting):
    _, world, code = order_waiting
    orders.answer(seller_code="S-91", code=code, status="accepted", runner_wanted=True, runner="R-00")
    meanwhile(world, "orders/", edit(world, picked_up_at="2026-12-23T10:00:00+04:00"))
    with pytest.raises(orders.OrderError, match="done"):
        orders.runner_step(runner="R-00", code=code, step="picked_up")
    assert world.json(PRIVATE, f"orders/{code}.json")["picked_up_at"] == "2026-12-23T10:00:00+04:00"


def test_noting_a_call_never_wipes_out_her_stop(online):
    _, world = online()
    calls.note_call("S-91")
    meanwhile(world, "calls/", edit(world, stopped_at="2026-12-23T10:00:00+04:00"))
    calls.note_call("S-91")
    log = world.json(PRIVATE, "calls/S-91.json")
    assert log["stopped_at"] and len(log["calls"]) == 2


def test_a_saved_write_whose_reply_was_lost_is_not_taken_for_somebody_elses(order_waiting):
    """The library sends the write again; the bucket then refuses it, because the first one was saved."""
    _, world, code = order_waiting
    world.lose_replies = 1
    assert orders.answer(seller_code="S-91", code=code, status="accepted")["status"] == "accepted"
    assert [h["step"] for h in world.json(PRIVATE, f"orders/{code}.json")["history"]] == ["waiting", "accepted"]


def test_one_call_whose_note_was_saved_and_reply_lost_is_noted_once(online):
    _, world = online()
    calls.note_call("S-91")
    world.lose_replies = 1
    calls.note_call("S-91")
    assert len(world.json(PRIVATE, "calls/S-91.json")["calls"]) == 2


def test_the_same_form_on_two_servers_makes_one_order(online):
    phone, world = online()
    publish_call_shop(phone)
    twin = {}

    def the_other_server_stores_it_first(name):
        """The same buyer, the same form: both files appear between this server's look and its write."""
        buyer = json.loads(json.dumps(twin["buyer"]))
        world.save(PRIVATE, name.replace("orders/", "buyers/"), buyer)
        world.save(PRIVATE, name, dict(twin["order"], order_code=name[7:-5], status="accepted"))

    code, _ = place_request(phone)
    twin["order"] = world.json(PRIVATE, f"orders/{code}.json")
    twin["buyer"] = world.json(PRIVATE, f"buyers/{code}.json")
    meanwhile(world, "orders/", the_other_server_stores_it_first)
    second, r = place_request(phone)
    assert r.status_code == 303 and r.headers["location"] == f"/o/{second}?lang=en"
    assert world.json(PRIVATE, f"orders/{second}.json")["status"] == "accepted"  # not put back to waiting
    assert sorted(world.names(PRIVATE, "orders/")) == sorted([f"orders/{code}.json", f"orders/{second}.json"])


def test_a_strangers_order_under_the_same_code_is_never_touched(online):
    phone, world = online()
    publish_call_shop(phone)
    code, _ = place_request(phone)
    mine = world.json(PRIVATE, f"orders/{code}.json")
    phone.cookies.clear()  # somebody else, who sends this very code
    phone.get("/s/091")
    r = phone.post("/api/orders", follow_redirects=False, data={
        "order_code": code, "sticker": "091", "p": "khalas", "quantity": "3", "name": "A Stranger",
        "phone": "+1 555 000 0008", "deliver_to": "liwa", "consent": "yes", "lang": "en"})
    assert r.status_code == 303 and code not in r.headers["location"]
    assert world.json(PRIVATE, f"orders/{code}.json") == mine
    assert world.json(PRIVATE, f"buyers/{code}.json")["name"] == "Test Buyer"


def test_two_buyers_who_get_one_code_at_the_same_moment_keep_their_own_numbers(online):
    phone, world = online()
    publish_call_shop(phone)
    code, _ = place_request(phone)
    other = dict(world.json(PRIVATE, f"buyers/{code}.json"), name="A Stranger", phone="+15550000008", visitor="f" * 16)

    meanwhile(world, "buyers/", lambda name: world.save(PRIVATE, name, dict(other, order_code=name[7:-5])))
    second, r = place_request(phone)
    assert r.status_code == 303 and second not in r.headers["location"]
    assert world.json(PRIVATE, f"buyers/{second}.json")["name"] == "A Stranger"
    mine = re.search(r"/o/([^?]+)", r.headers["location"]).group(1)
    assert world.json(PRIVATE, f"buyers/{mine}.json")["name"] == "Test Buyer"


def test_closing_the_hall_screen_is_never_undone_by_an_event_in_flight(online):
    """The other process closes with a storage client of its own, between this one's read and its write."""
    phone, world = online()
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    closed = []

    def close(name):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        closed.append(subprocess.run([sys.executable, "-m", "server.stage", "close", "--seller", "S-91"], cwd=ROOT, env=env,
                                     capture_output=True, text=True, timeout=60).stdout)

    wait, stage.HOOK_SECONDS = stage.HOOK_SECONDS, 60  # the event itself, not the short wait her call gives it
    try:
        meanwhile(world, "stage/", close)
        publish_call_shop(phone)
    finally:
        stage.HOOK_SECONDS = wait
    assert closed and closed[0].startswith("STAGE CLOSED") and world.names(PRIVATE, "stage/") == []


def test_two_servers_events_are_both_kept(online):
    _, world = online()
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    other = {"seq": 102, "type": "heard", "at": stage._now().isoformat(), "words_ar": "", "products": []}
    meanwhile(world, "stage/", edit(world, events=[other]))
    stage.note("S-91", "ask_again")
    assert [(e["seq"], e["type"]) for e in world.json(PRIVATE, "stage/S-91.json")["events"]] == [(102, "heard"), (103, "ask_again")]


def test_a_newer_draft_is_not_deleted_with_the_one_that_was_published(online, monkeypatch):
    phone, world = online()
    body = shop_call()
    sha = phone.post("/api/agent/tools/create_draft_shop", json=body, headers=HEADERS).json()["read_back_sha256"]
    newer = dict(world.json(PRIVATE, "drafts/S-91.json"), stored_at="newer")
    meanwhile(world, "catalogue/", lambda name: world.save(PRIVATE, "drafts/S-91.json", newer))
    r = phone.post(PUBLISH, headers=HEADERS, json={"call_token": body["call_token"], "read_back_sha256": sha, "seller_said_yes": True})
    assert r.status_code == 200 and world.json(PRIVATE, "drafts/S-91.json")["stored_at"] == "newer"


def test_deleting_an_old_draft_never_deletes_the_new_one_she_has_just_made(online):
    from datetime import timedelta

    phone, world = online()
    phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS)
    fresh = world.json(PRIVATE, "drafts/S-91.json")
    world.save(PRIVATE, "drafts/S-91.json", dict(fresh, stored_at=(orders.clock() - timedelta(days=30)).isoformat()))
    real = cloud.delete

    def she_calls_again(*a, **k):
        world.save(PRIVATE, "drafts/S-91.json", fresh)
        real(*a, **k)

    cloud.delete, back = she_calls_again, real
    try:
        assert orders.purge() == 0
    finally:
        cloud.delete = back
    assert world.json(PRIVATE, "drafts/S-91.json") == fresh


def test_a_photo_added_while_she_publishes_is_kept(online):
    phone, world = online()
    publish_call_shop(phone)

    def a_runner_adds_a_photo(name):
        entry = world.json(PRIVATE, name)
        entry["products"][0]["photo"] = "m/S-91/p1.jpg"
        world.save(PRIVATE, name, entry)

    meanwhile(world, "catalogue/", a_runner_adds_a_photo)
    publish_call_shop(phone, words_ar=CALL["words_ar"].replace("بخمسة وثلاثين", "بأربعين"),
                      products=[dict(CALL["products"][0], price_quote="بأربعين درهم"), CALL["products"][1]])
    entry = world.json(PRIVATE, "catalogue/S-91.json")
    assert entry["products"][0]["photo"] == "m/S-91/p1.jpg" and entry["products"][0]["price"]["value"] == 40


def test_a_record_that_never_stops_changing_is_an_error_not_a_guess(online, monkeypatch):
    _, world = online()
    monkeypatch.setattr(private_store.time, "sleep", lambda *_: None)
    world.save(PRIVATE, "calls/S-91.json", {"seller_code": "S-91", "calls": []})
    world.before_write = lambda bucket, name: world.save(PRIVATE, name, {"seller_code": "S-91", "calls": []})
    with pytest.raises(private_store.StoreUnavailable, match="busy"):
        calls.note_call("S-91")


@pytest.mark.parametrize("where", ["bucket", "folder"])
def test_the_store_refuses_a_write_or_delete_over_a_newer_version(online, phone, where):
    if where == "bucket":
        online()
    private_store.put("calls/S-91.json", {"n": 1})
    _, version = private_store.read("calls/S-91.json")
    private_store.write("calls/S-91.json", {"n": 2}, version)
    for act in (lambda: private_store.write("calls/S-91.json", {"n": 3}, version),
                lambda: private_store.write("calls/S-91.json", {"n": 3}, 0),
                lambda: private_store.delete("calls/S-91.json", version)):
        with pytest.raises(cloud.Conflict):
            act()
    assert private_store.get("calls/S-91.json") == {"n": 2}


# ---------- two real servers ----------

def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def two_servers(online):
    phone, world = online()
    publish_call_shop(phone)
    env = dict(os.environ, SILAH_SITE="web")
    running, urls = [], []
    for _ in range(2):
        port = free_port()
        running.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "server.app:app", "--port", str(port), "--log-level", "error"],
                                        cwd=ROOT, env=env))
        urls.append(f"http://127.0.0.1:{port}")
    try:
        for url in urls:
            until = time.monotonic() + 40
            while True:
                try:
                    if httpx.get(url + "/ready", timeout=5).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                assert time.monotonic() < until, "a server did not start"
                time.sleep(0.1)
        yield urls, world
    finally:
        for p in running:
            p.terminate()
        for p in running:
            p.wait(15)


def test_two_real_servers_never_both_record_a_different_answer(two_servers):
    urls, world = two_servers
    codes = [order.make_order_code("S-91") for _ in range(12)]
    for code in codes:
        world.save(PRIVATE, f"orders/{code}.json", {
            "order_code": code, "seller_code": "S-91", "sticker": "091", "product_id": "khalas", "quantity": 3,
            "quantity_accepted": None, "status": "waiting", "created_at": orders.now_iso(), "seq": 1, "history": []})
    world.latency = 0.04
    token = tok("S-91", "orders")

    def said(code, status):
        first = {"saved": False, "order_code": code, "answer": status, "quantity": 3}
        return talk(("tool", first), ("agent", ("للتأكيد، نرفض هذا الطلب" if status == "declined" else "للتأكيد") + ": ٣ من khalas. صح؟"), ("user", "إي، صح."))

    def say(url, code, status):
        r = httpx.post(url + "/api/agent/tools/set_order_status", headers=HEADERS, timeout=30, json={
            "call_token": token, "speaking_with_seller": True, "she_said_yes": True, "order_code": code, "status": status, "conversation": said(code, status)})
        return status, r

    with ThreadPoolExecutor(2) as pool:
        for code in codes:
            both = [pool.submit(say, url, code, status) for url, status in zip(urls, ("accepted", "declined"))]
            got = [b.result() for b in both]
            told_yes = [status for status, r in got if r.status_code == 200]
            stored = world.json(PRIVATE, f"orders/{code}.json")
            assert told_yes == [stored["status"]], (code, [(s, r.status_code, r.text) for s, r in got])
            refused = next(r for _, r in got if r.status_code != 200)
            assert refused.status_code == 409 and refused.json()["recorded_status"] == stored["status"]
            assert [h["step"] for h in stored["history"]] == told_yes
