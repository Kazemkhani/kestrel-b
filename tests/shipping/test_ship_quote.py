"""Asking all carriers at once: the 5-second limit, parallel calls, the cache, the not-available case, and keys never leaking."""

from __future__ import annotations

import asyncio
import logging
import time

import httpx
import pytest
from ship_helpers import FAKE_KEYS, SECRET_VALUES, sandbox_handler

from shipping import page, quote
from shipping.cache import QuoteCache
from shipping.carriers import ALL, BY_KEY
from shipping.carriers.base import Carrier
from shipping.models import ERROR, FIXTURE, NOT_AVAILABLE, OK, SANDBOX, TIMEOUT, Quote
from shipping.places import Parcel
from shipping.quote import TIMEOUT_SECONDS, get_quotes, source_for

PARCEL = Parcel(town="liwa", city="dubai", kg=2.0)


class Slow(Carrier):
    """A stand-in carrier that answers after `delay` seconds."""

    env = ("SLOW_KEY",)

    def __init__(self, key: str, delay: float):
        self.key, self.name, self.delay, self.calls = key, key.title(), delay, 0

    async def ask(self, client, parcel, creds):
        self.calls += 1
        await asyncio.sleep(self.delay)
        return 200, {"price": 10.0}

    def parse(self, status, body, source):
        return self.ok(source, body["price"], 1, 1, None)


def run(*args, **kwargs):
    return asyncio.run(get_quotes(*args, **kwargs))


# --- timeout --------------------------------------------------------------


def test_the_limit_is_five_seconds():
    assert TIMEOUT_SECONDS == 5.0


def test_a_slow_carrier_times_out_and_the_others_still_answer():
    fast, slow = Slow("fast", 0.01), Slow("slow", 10)
    started = time.monotonic()
    quotes = run(PARCEL, environ={"SLOW_KEY": "x"}, timeout=0.2, carriers=[fast, slow], cache=QuoteCache())
    elapsed = time.monotonic() - started
    assert [q.status for q in quotes] == [OK, TIMEOUT]
    assert elapsed < 3.0  # the slow carrier sleeps for 10; the room above 0.2 is for a busy machine


def test_an_http_timeout_from_the_network_is_a_timeout():
    def handle(request):
        raise httpx.ReadTimeout("read timed out", request=request)

    q = run(PARCEL, environ=FAKE_KEYS, carriers=[BY_KEY["dhl"]], transport=httpx.MockTransport(handle), cache=QuoteCache())[0]
    assert q.status == TIMEOUT and q.price_aed is None


def test_a_timeout_shows_a_plain_line_on_the_page():
    html = page.render(parcel=PARCEL, quotes=[Quote("UPS", TIMEOUT, SANDBOX)], standin=False)
    assert "no answer within 5 seconds" in html and 'data-status="timeout"' in html


def test_a_timeout_is_not_cached_so_the_next_visitor_asks_again():
    slow, cache = Slow("slow", 10), QuoteCache()
    for _ in range(2):
        run(PARCEL, environ={"SLOW_KEY": "x"}, timeout=0.05, carriers=[slow], cache=cache)
    assert slow.calls == 2 and len(cache) == 0


# --- parallel -------------------------------------------------------------


def test_carriers_are_asked_in_parallel():
    carriers = [Slow(f"c{i}", 0.3) for i in range(4)]
    started = time.monotonic()
    quotes = run(PARCEL, environ={"SLOW_KEY": "x"}, carriers=carriers, cache=QuoteCache())
    assert all(q.status == OK for q in quotes)
    assert time.monotonic() - started < 0.9  # one after another would take 1.2 s


def test_one_quote_per_carrier_in_page_order():
    quotes = run(PARCEL, environ={})
    assert [q.carrier for q in quotes] == ["Aramex", "DHL Express", "FedEx", "UPS"]


# --- not available ------------------------------------------------------


def test_offline_ghayathi_shows_not_available_for_the_stand_in_carriers():
    quotes = {q.carrier: q for q in run(Parcel("ghayathi", "dubai", 2.0), environ={"OFFLINE": "1"})}
    assert quotes["FedEx"].status == NOT_AVAILABLE and quotes["UPS"].status == NOT_AVAILABLE
    assert quotes["Aramex"].status == OK and quotes["DHL Express"].status == OK


def test_not_available_from_the_sandbox_for_every_carrier():
    answers = {c.key: "not_available" for c in ALL}
    quotes = run(PARCEL, environ=FAKE_KEYS, transport=httpx.MockTransport(sandbox_handler(answers)), cache=QuoteCache())
    assert {q.status for q in quotes} == {NOT_AVAILABLE}
    assert {q.source for q in quotes} == {SANDBOX}


def test_not_available_wording_on_the_page():
    html = page.render(parcel=PARCEL, quotes=[Quote("FedEx", NOT_AVAILABLE, SANDBOX)], standin=False)
    assert "not available from this town" in html
    assert "AED" not in html.split('data-test="results"')[1]


def test_not_available_is_cached():
    cache = QuoteCache()
    seen: list[httpx.Request] = []
    transport = httpx.MockTransport(sandbox_handler({"dhl": "not_available"}, seen))
    for _ in range(2):
        q = run(PARCEL, environ=FAKE_KEYS, carriers=[BY_KEY["dhl"]], transport=transport, cache=cache)[0]
    assert q.status == NOT_AVAILABLE and q.cached and len(seen) == 1


# --- cache ----------------------------------------------------------------


def test_a_repeat_question_is_answered_from_the_cache():
    cache = QuoteCache()
    seen: list[httpx.Request] = []
    transport = httpx.MockTransport(sandbox_handler({}, seen))
    first = run(PARCEL, environ=FAKE_KEYS, transport=transport, cache=cache)
    calls = len(seen)
    second = run(PARCEL, environ=FAKE_KEYS, transport=transport, cache=cache)
    assert len(seen) == calls  # no new request
    assert not any(q.cached for q in first) and all(q.cached for q in second)
    assert [q.price_aed for q in first] == [q.price_aed for q in second]


def test_a_different_parcel_is_a_different_question():
    cache = QuoteCache()
    slow = Slow("s", 0)
    for kg in (1.0, 2.0):
        run(Parcel("liwa", "dubai", kg), environ={"SLOW_KEY": "x"}, carriers=[slow], cache=cache)
    assert slow.calls == 2


def test_cache_entries_expire():
    now = [0.0]
    cache = QuoteCache(ttl=60, clock=lambda: now[0])
    cache.put("k", Quote("X", OK, SANDBOX, 1.0))
    now[0] = 59
    assert cache.get("k") is not None
    now[0] = 60
    assert cache.get("k") is None


def test_cache_keeps_at_most_max_items_and_drops_the_oldest():
    cache = QuoteCache(max_items=3)
    for i in range(5):
        cache.put(i, Quote("X", OK, SANDBOX, 1.0))
    assert len(cache) == 3 and cache.get(0) is None and cache.get(4) is not None


def test_errors_are_not_cached():
    cache = QuoteCache()
    cache.put("k", Quote("X", ERROR, SANDBOX))
    assert len(cache) == 0


# --- sandbox or fixture -------------------------------------------------


def test_fixture_when_keys_are_missing_or_offline_sandbox_when_all_keys_are_set():
    dhl = BY_KEY["dhl"]
    assert source_for(dhl, {}) == FIXTURE
    partial = {k: v for k, v in FAKE_KEYS.items() if k != "DHL_API_SECRET"}
    assert source_for(dhl, partial) == FIXTURE
    assert source_for(dhl, FAKE_KEYS) == SANDBOX
    assert source_for(dhl, {**FAKE_KEYS, "OFFLINE": "1"}) == FIXTURE
    assert source_for(dhl, {**FAKE_KEYS, "DHL_API_KEY": "   "}) == FIXTURE


def test_offline_never_touches_the_network():
    def handle(request):
        raise AssertionError(f"network call to {request.url.host}")

    quotes = run(PARCEL, environ={**FAKE_KEYS, "OFFLINE": "1"}, transport=httpx.MockTransport(handle), cache=QuoteCache())
    assert {q.source for q in quotes} == {FIXTURE} and {q.status for q in quotes} == {OK}


# --- keys never leak ----------------------------------------------------


def test_keys_never_reach_logs_quotes_or_the_page_on_success(caplog):
    caplog.set_level(logging.DEBUG)
    quotes = run(PARCEL, environ=FAKE_KEYS, transport=httpx.MockTransport(sandbox_handler({})), cache=QuoteCache())
    shown = caplog.text + repr(quotes) + page.render(parcel=PARCEL, quotes=quotes, standin=False)
    assert all(q.status == OK for q in quotes)
    for secret in SECRET_VALUES:
        assert secret not in shown


def test_keys_never_reach_logs_quotes_or_the_page_when_a_call_fails(caplog):
    caplog.set_level(logging.DEBUG)

    def handle(request):
        # an exception whose text carries a key, as a badly behaved library might
        raise httpx.ConnectError(f"failed for {request.url} {' '.join(SECRET_VALUES)}", request=request)

    quotes = run(PARCEL, environ=FAKE_KEYS, transport=httpx.MockTransport(handle), cache=QuoteCache())
    shown = caplog.text + repr(quotes) + page.render(parcel=PARCEL, quotes=quotes, standin=False)
    assert {q.status for q in quotes} == {ERROR}
    for secret in SECRET_VALUES:
        assert secret not in shown


def test_the_module_cache_is_used_by_default():
    run(PARCEL, environ={})
    assert len(quote.CACHE) == len(ALL)


@pytest.mark.parametrize("carrier", ALL, ids=lambda c: c.key)
def test_each_carrier_reads_keys_only_from_its_named_environment_variables(carrier):
    names = set(carrier.env)
    assert names and all(n.startswith(carrier.key.upper() + "_") for n in names)
    assert carrier.creds({n: "x" for n in names}) is not None


def test_readme_names_every_key_variable_and_libraries_md_names_httpx():
    from ship_helpers import ROOT

    readme = (ROOT / "shipping" / "README.md").read_text(encoding="utf-8")
    for carrier in ALL:
        for name in carrier.env:
            assert f"`{name}`" in readme
    assert "httpx" in (ROOT / "shipping" / "LIBRARIES.md").read_text(encoding="utf-8")


# --- sandbox budget -----------------------------------------------------


def test_each_carrier_is_asked_at_most_its_budget_a_minute_and_the_rest_wait():
    fast, clock = Slow("fast", 0), [0.0]
    budget = quote.AskBudget(limit=3, window=60.0, clock=lambda: clock[0])
    weights = [1.0, 1.5, 2.0, 2.5, 3.0]
    statuses = [
        run(Parcel(town="liwa", city="dubai", kg=kg), environ={"SLOW_KEY": "x"}, carriers=[fast],
            cache=QuoteCache(), budget=budget)[0].status
        for kg in weights
    ]
    assert statuses == [OK, OK, OK, ERROR, ERROR]
    assert fast.calls == 3
    clock[0] = 61.0
    again = run(PARCEL, environ={"SLOW_KEY": "x"}, carriers=[fast], cache=QuoteCache(), budget=budget)[0]
    assert again.status == OK and fast.calls == 4


def test_cache_hits_and_fixtures_never_spend_the_budget():
    fast, cache = Slow("fast", 0), QuoteCache()
    budget = quote.AskBudget(limit=1)
    for _ in range(5):
        assert run(PARCEL, environ={"SLOW_KEY": "x"}, carriers=[fast], cache=cache, budget=budget)[0].status == OK
    assert fast.calls == 1
    offline = run(PARCEL, environ={"OFFLINE": "1"}, cache=QuoteCache(), budget=quote.AskBudget(limit=0))
    assert {q.status for q in offline} == {OK}
