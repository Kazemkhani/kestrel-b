"""Slow, failing or hanging storage: what a visitor, a seller on the phone and the rest of the site see."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from server import agent_tools, catalogue, events, orders, private_store, registry
from tests.phone.conftest import HEADERS, StubModels, place_request, publish_call_shop, shop_call
from tests.reliability.conftest import EVENTS, PRIVATE, forget


def a_minute_passes(code="S-91"):
    if code in catalogue._cache:
        at, entry = catalogue._cache[code]
        catalogue._cache[code] = (at - 61, entry)
    registry._cache["at"] -= 61


def seconds(fn) -> float:
    start = time.monotonic()
    fn()
    return time.monotonic() - start


# ---------- a brief fault never hides a real shop ----------

def test_a_storage_blip_keeps_showing_the_shop_it_already_knows(online):
    """Until 23 Dec 2026 one failed read was remembered as "no shop" for a minute, though a good copy was in memory."""
    phone, world = online()
    publish_call_shop(phone)
    world.down = True
    a_minute_passes()
    assert phone.get("/s/091").status_code == 200
    world.down = False
    a_minute_passes()
    assert phone.get("/s/091").status_code == 200


def test_a_shop_first_opened_during_a_fault_opens_as_soon_as_storage_is_back(online, monkeypatch):
    phone, world = online()
    publish_call_shop(phone)
    forget()
    registry.reachable()  # the registry is known, her shop is not
    world.down = True
    assert phone.get("/s/091").status_code == 503  # an apology, never "not in use"
    world.down = False
    assert phone.get("/s/091").status_code == 200  # not remembered as missing


def test_the_registry_keeps_its_last_good_copy_for_an_hour_and_no_longer(online):
    phone, world = online()
    publish_call_shop(phone)
    world.down = True
    a_minute_passes()
    assert phone.get("/s/091").status_code == 200
    registry._cache["at"] -= 3601
    assert phone.get("/s/091").status_code == 503


def test_a_closed_shop_closes_within_the_minute(online):
    phone, world = online()
    publish_call_shop(phone)
    entry = world.json(PRIVATE, "catalogue/S-91.json")
    world.save(PRIVATE, "catalogue/S-91.json", dict(entry, status="closed"))
    a_minute_passes()
    assert 'data-test="shop"' not in phone.get("/s/091").text


def test_a_slow_read_from_before_her_yes_never_undoes_her_new_page(online):
    phone, world = online()
    publish_call_shop(phone)
    old = catalogue.seller("S-91")
    a_minute_passes()
    world.slow = {"catalogue/": 0.4}
    reader = threading.Thread(target=lambda: catalogue.seller("S-91"))
    reader.start()
    time.sleep(0.1)
    catalogue.remember("S-91", dict(old, stall_kind="new"))
    reader.join()
    assert catalogue.seller("S-91")["stall_kind"] == "new"


# ---------- slow storage never freezes a page ----------

def test_a_slow_read_waits_a_second_once_and_then_nobody_waits(online):
    phone, world = online()
    publish_call_shop(phone)
    phone.get("/s/091")
    a_minute_passes()
    world.slow = {"catalogue/": 2.5, "registry": 2.5}
    first = seconds(lambda: phone.get("/s/091"))
    assert first < 4  # a second for the registry and a second for her shop, not two and a half for each
    assert seconds(lambda: phone.get("/s/091")) < 0.4


def test_everyone_who_opens_a_shop_at_once_shares_one_read(online):
    phone, world = online()
    publish_call_shop(phone)
    forget()
    world.asked.clear()
    world.latency = 0.1
    with ThreadPoolExecutor(12) as pool:
        assert all(pool.map(lambda _: catalogue.seller("S-91"), range(12)))
    assert world.asked.count(("get", "catalogue/S-91.json")) == 1


def test_a_slow_event_write_does_not_hold_the_shop_page(online):
    phone, world = online()
    publish_call_shop(phone)
    phone.get("/s/091")
    world.slow = {"events/": 1.0}
    assert seconds(lambda: phone.get("/s/091?lang=en")) < 0.9  # two events, each waited for a quarter of a second
    before = len(world.names(EVENTS))
    assert events.flush() == 0 and len(world.names(EVENTS)) > before  # and both are stored all the same


def test_an_event_that_fails_later_is_counted_logged_and_not_called_stored(online, caplog):
    phone, world = online()
    world.roles[EVENTS] = "none"
    world.slow = {"events/": 0.5}
    assert events.record("scan", "091", "S-91", visitor="a" * 16) is not None  # still being written
    events.flush()
    assert events.write_failures()["write"] == 1 and "an event was not stored (Forbidden)" in caplog.text
    assert events.view("a" * 16)["S-91"]  # she did open the shop, so she may order


@pytest.mark.parametrize("path", ["/healthz", "/", "/s/000", "/shop/brand/brand.css"])
def test_forty_requests_waiting_for_storage_do_not_stop_the_other_pages(online, serve, path):
    """Pages share a pool of threads, 40 by default: 40 requests on slow storage used to hold every one of them."""
    phone, world = online()
    base = serve()
    httpx.get(base + path, timeout=20)
    world.slow = {"orders/": 2.5}
    with ThreadPoolExecutor(45) as pool, httpx.Client(timeout=20, limits=httpx.Limits(max_connections=60)) as many:
        waiting = [pool.submit(many.get, base + "/o/S91-222222") for _ in range(42)]
        time.sleep(0.6)
        waited = seconds(lambda: httpx.get(base + path, timeout=20))
        assert not any(w.done() for w in waiting)
        assert waited < 1.2, f"{path} waited {waited:.1f} s"
        assert {w.result().status_code for w in waiting} == {404}


def test_a_slow_translation_does_not_freeze_every_other_page(phone, serve, monkeypatch):
    class Slow(StubModels):
        def translate(self, fields):
            time.sleep(2)
            return super().translate(fields)

    monkeypatch.setitem(agent_tools.MODELS, "factory", Slow)
    base, body = serve(), shop_call()
    with ThreadPoolExecutor(1) as pool:
        call = pool.submit(httpx.post, base + "/api/agent/tools/create_draft_shop", json=body, headers=HEADERS, timeout=30)
        time.sleep(0.3)
        assert seconds(lambda: httpx.get(base + "/healthz", timeout=30)) < 1
        assert not call.done() and call.result().status_code == 200


def test_storage_that_hangs_is_given_up_well_before_cloud_run_ends_the_request(online):
    """Cloud Run ends a request at 30 seconds; the library's own limits are 60 seconds a try and 120 in all."""
    _, world = online()
    world.latency = 8
    start = time.monotonic()
    with pytest.raises(private_store.StoreUnavailable):
        private_store.get("orders/S91-222222.json")
    assert time.monotonic() - start < 8


# ---------- the first order after a restart ----------

def old_events(world, n):
    from datetime import timedelta

    for i in range(n):
        at = events.clock() - timedelta(minutes=5, seconds=i)
        e = events.make("scan", "000", "S-00", visitor="b" * 16, fixture=True, now=at)
        world.save(EVENTS, events._name(e), e)


def test_the_first_order_after_a_restart_reads_only_the_newest_events(online):
    """It used to download every event ever written, one at a time: 15 seconds with the 357 stored on 23 Dec 2026."""
    phone, world = online()
    publish_call_shop(phone)
    old_events(world, 360)
    phone.get("/s/091")
    page = phone.get("/o/091?p=khalas").text
    forget()
    world.asked.clear()
    world.latency = 0.04
    _, r = place_request_again(phone, page)
    assert r.status_code == 303, r.text
    assert len(world.asked) < 60, len(world.asked)


def place_request_again(phone, page):
    """Send the form that was already open on her phone when the server restarted."""
    import re

    code = re.search(r'name="order_code" value="([^"]+)"', page).group(1)
    return code, phone.post("/api/orders", follow_redirects=False, data={
        "order_code": code, "order_sig": re.search(r'name="order_sig" value="([^"]*)"', page).group(1), "sticker": "091", "p": "khalas", "quantity": "1", "name": "Test Buyer",
        "phone": "+1 555 000 0009", "deliver_to": "liwa", "consent": "yes", "lang": "en"})


@pytest.mark.parametrize("roles", [{EVENTS: "objectCreator"}, {EVENTS: "none"}])
def test_please_wait_a_moment_is_true_when_the_past_cannot_be_read(online, monkeypatch, roles):
    """After a restart, with events it may not list, the server forgets who opened the shop. It then asks the buyer to
    wait and send again, and sending again must work."""
    phone, world = online()
    publish_call_shop(phone)
    world.roles.update(roles)
    phone.get("/s/091")
    page = phone.get("/o/091?p=khalas").text
    forget()
    _, r = place_request_again(phone, page)
    assert r.status_code == 400 and "wait a moment" in r.text
    code, r = place_request_again(phone, page)
    assert r.status_code == 303 and orders.get(code)["status"] == "waiting"


def test_looking_back_stops_at_its_limit(online, monkeypatch):
    _, world = online()
    old_events(world, 100)
    monkeypatch.setattr(events, "LOOK_BACK_MAX", 32)
    events.look_back(lambda: False)
    assert world.calls["get"] == 32


def test_an_order_file_that_has_not_changed_is_read_once(online):
    phone, world = online()
    publish_call_shop(phone)
    code, _ = place_request(phone)
    orders.waiting_for("S-91")
    world.asked.clear()
    assert [o["order_code"] for o in orders.waiting_for("S-91")] == [code]
    assert world.asked == [("list", "orders/S91-")]
    world.save(PRIVATE, f"orders/{code}.json", dict(world.json(PRIVATE, f"orders/{code}.json"), quantity=7))
    assert orders.waiting_for("S-91")[0]["quantity"] == 7  # changed by another process: read again


# ---------- somebody must be able to notice ----------

def test_ready_says_when_the_records_cannot_be_read(online):
    phone, world = online()
    assert phone.get("/ready").json() == {"ok": True}
    world.down = True
    a_minute_passes()
    assert phone.get("/ready").status_code == 503
    assert phone.get("/healthz").status_code == 200  # the server itself is up


def test_one_storage_client_for_the_whole_server(online):
    from server import cloud

    online()
    assert cloud._client() is cloud._client()
