"""Requests that arrive together: the limits hold, one seller never waits for another, and slow storage never
stops the site. Each test fails if its lock, or the thread pool behind it, is taken out."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from server import orders, private_store, ratelimit
from tests.phone.conftest import RUNNER_TOKEN, place_request, publish_call_shop


@pytest.fixture(autouse=True)
def clean():
    ratelimit.reset()
    yield
    ratelimit.reset()


def together(n, fn):
    start = threading.Barrier(n)

    def run(i):
        start.wait()
        return fn(i)

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(run, range(n)))


@pytest.fixture()
def slow_clock(monkeypatch):
    """Every look at the clock pauses, so another thread always gets in between a check and what follows it."""
    def clock():
        time.sleep(0.002)
        return time.monotonic()

    for limiter in (ratelimit._order_minute, ratelimit._order_day, ratelimit._order_seller):
        monkeypatch.setattr(limiter, "clock", clock)


def test_requests_together_never_pass_the_visitor_limit(slow_clock):
    got = together(16, lambda _: ratelimit.reserve_order("S-91", "v" * 16))
    assert got.count(None) == ratelimit.ORDER_VISITOR_PER_MINUTE


def test_one_limiter_on_its_own_never_lets_too_many_through():
    def clock():
        time.sleep(0.002)
        return time.monotonic()

    limiter = ratelimit.Limiter(3, clock=clock)
    assert together(16, lambda _: limiter.allow("k")).count(True) == 3


def test_requests_together_never_pass_the_seller_limit(monkeypatch, slow_clock):
    monkeypatch.setattr(ratelimit._order_seller, "limit", 5)
    got = together(24, lambda i: ratelimit.reserve_order("S-91", f"{i:016x}"))
    assert got.count(None) == 5


def test_a_refused_request_gives_its_place_back_but_endless_tries_stop():
    for _ in range(ratelimit.ORDER_ATTEMPTS_PER_MINUTE):
        assert ratelimit.reserve_order("S-91", "v" * 16) is None
        ratelimit.refund_order("S-91", "v" * 16)
    assert ratelimit._order_minute.hits("v" * 16) == ratelimit._order_seller.hits("S-91") == 0
    assert ratelimit.reserve_order("S-91", "v" * 16) == "attempt_limit"


def test_a_form_with_a_mistake_spends_nothing(phone):
    publish_call_shop(phone)
    _, r = place_request(phone, consent="")
    assert r.status_code == 400
    assert ratelimit._order_seller.hits("S-91") == 0
    _, r = place_request(phone)
    assert r.status_code == 303
    assert ratelimit._order_seller.hits("S-91") == 1


def test_a_store_that_is_down_spends_nothing(phone, monkeypatch):
    publish_call_shop(phone)

    def down(*_):
        raise private_store.StoreUnavailable("down")

    monkeypatch.setattr(private_store, "write", down)
    _, r = place_request(phone)
    assert r.status_code == 503
    assert ratelimit._order_seller.hits("S-91") == 0


def test_only_one_of_two_answers_given_together_counts(phone, monkeypatch):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    real = private_store.read
    monkeypatch.setattr(private_store, "read", lambda n: (real(n), time.sleep(0.02))[0])

    def say(i):
        try:
            return orders.answer(seller_code="S-91", code=code, status=("accepted", "declined")[i])["status"]
        except orders.OrderError as exc:
            return exc.reason

    got = together(2, say)
    assert got.count("already_answered") == 1
    assert orders.get(code)["status"] in got


def test_slow_storage_for_one_seller_does_not_hold_up_another(phone):
    with orders._seller_lock("S-91"):
        with pytest.raises(orders.OrderError):  # answered at once: not found, not stuck behind S-91
            done = ThreadPoolExecutor(1).submit(orders.answer, seller_code="S-92", code="S92-ABCDEF", status="accepted")
            done.result(timeout=2)


def test_the_site_answers_while_a_runner_step_waits_for_storage(phone, monkeypatch):
    from fastapi.testclient import TestClient

    from server.app import app

    gate, entered = threading.Event(), threading.Event()

    def slow(**_):
        entered.set()
        assert gate.wait(5)
        raise orders.OrderError("done")

    monkeypatch.setattr(orders, "runner_step", slow)
    with TestClient(app) as client, ThreadPoolExecutor(2) as pool:  # one event loop for both requests
        step = pool.submit(client.post, f"/r/{RUNNER_TOKEN}/step", data={"order_code": "S91-ABCDEF", "step": "picked_up"},
                           follow_redirects=False)
        assert entered.wait(3)
        health = pool.submit(client.get, "/healthz")
        try:
            assert health.result(timeout=2).status_code == 200
        finally:
            gate.set()
        assert step.result(timeout=5).status_code == 303


# ---------- a shared network, and a hostile one ----------

PRODUCT = {"product_id": "khalas", "names": {"ar": "خلاص"}, "unit_label": {}, "price": {"value": 35}}


def request_from(network, i):
    """One request from a new buyer on this network; the reason if it is refused, else "stored"."""
    from server import order

    try:
        orders.create(code=order.make_order_code("S-91"), seller_code="S-91", sticker="091", product=PRODUCT, quantity=1,
                      name="Test Buyer", phone="+15550000009", deliver_to="liwa", consent=True, fixture=True,
                      visitor=f"{network}-{i}", origin=network)
        return "stored"
    except orders.OrderError as exc:
        return exc.reason


@pytest.fixture()
def viewed(phone, monkeypatch):
    monkeypatch.setattr(orders, "viewed_shop", lambda *_: orders.clock())  # every buyer is new and has seen her shop


def test_twenty_buyers_on_one_halls_wifi_all_get_through(viewed):
    assert [request_from("hall", i) for i in range(20)] == ["stored"] * 20


def test_two_hostile_networks_cannot_fill_her_list(viewed):
    for i in range(60):
        request_from("bad-1", i)
        request_from("bad-2", i)
    assert len(orders.waiting_for("S-91")) <= orders.MAX_WAITING_PER_SELLER // 2
    assert request_from("a-buyer-at-home", 0) == "stored"


def test_requests_with_no_known_network_share_one_allowance(viewed):
    got = [request_from(None, i) for i in range(60)]
    assert got.count("stored") <= orders.MAX_WAITING_PER_ORIGIN
