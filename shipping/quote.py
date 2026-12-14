"""Ask every carrier at once and collect one Quote from each.

A carrier is asked through its sandbox when all its keys are in the
environment and OFFLINE is not "1". Otherwise its answer comes from the
example fixture. Each sandbox call has TIMEOUT_SECONDS, token included; a
slow carrier never holds up the others.

Nothing here logs. An exception from a carrier becomes status "error" and
its text is dropped, because it can carry a URL or header.

Each carrier's sandbox is asked at most SANDBOX_ASKS_PER_MINUTE times a
minute from this server (cache hits do not count). Past that, the carrier
shows "could not get a test price" until the minute has passed, so a visitor
stepping through every town, city and weight cannot get our keys throttled.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping

import httpx

from shipping import examples
from shipping.cache import QuoteCache
from shipping.carriers import ALL, Carrier
from shipping.models import FIXTURE, SANDBOX, TIMEOUT, Quote, failed
from shipping.places import Parcel

TIMEOUT_SECONDS = 5.0
CACHE = QuoteCache()
SANDBOX_ASKS_PER_MINUTE = 30


class AskBudget:
    """At most `limit` sandbox asks per carrier in any `window` seconds, in memory."""

    def __init__(self, limit: int = SANDBOX_ASKS_PER_MINUTE, window: float = 60.0,
                 clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self._asks: dict[str, deque] = {}

    def spend(self, carrier_key: str) -> bool:
        now = self.clock()
        asks = self._asks.setdefault(carrier_key, deque())
        while asks and now - asks[0] >= self.window:
            asks.popleft()
        if len(asks) >= self.limit:
            return False
        asks.append(now)
        return True

    def clear(self) -> None:
        self._asks.clear()


BUDGET = AskBudget()


def source_for(carrier: Carrier, environ: Mapping[str, str]) -> str:
    if environ.get("OFFLINE") == "1" or carrier.creds(environ) is None:
        return FIXTURE
    return SANDBOX


async def quote_one(
    carrier: Carrier,
    parcel: Parcel,
    client: httpx.AsyncClient,
    environ: Mapping[str, str],
    timeout: float,
    cache: QuoteCache,
    budget: AskBudget | None = None,
) -> Quote:
    source = source_for(carrier, environ)
    key = (carrier.key, source, parcel)
    hit = cache.get(key)
    if hit is not None:
        return hit
    if source == FIXTURE:
        quote = examples.answer(carrier, parcel)
    elif not (budget or BUDGET).spend(carrier.key):
        return failed(carrier.name, source)  # over this minute's sandbox budget; not cached
    else:
        creds = carrier.creds(environ) or {}
        try:
            status, body = await asyncio.wait_for(carrier.ask(client, parcel, creds), timeout)
        except (asyncio.TimeoutError, httpx.TimeoutException):
            quote = failed(carrier.name, source, TIMEOUT)
        except Exception:  # noqa: BLE001 - any failure is shown as "could not get a test price"
            quote = failed(carrier.name, source)
        else:
            try:
                quote = carrier.parse(status, body, source)
            except Exception:  # noqa: BLE001 - an unexpected shape is an unusable answer
                quote = failed(carrier.name, source)
    cache.put(key, quote)
    return quote


async def get_quotes(
    parcel: Parcel,
    environ: Mapping[str, str] | None = None,
    timeout: float = TIMEOUT_SECONDS,
    carriers: Iterable[Carrier] = ALL,
    transport: httpx.AsyncBaseTransport | None = None,
    cache: QuoteCache | None = None,
    budget: AskBudget | None = None,
) -> list[Quote]:
    """One Quote per carrier, in the carriers' order, all asked in parallel."""
    env = os.environ if environ is None else environ
    store = CACHE if cache is None else cache
    async with httpx.AsyncClient(timeout=timeout, transport=transport, follow_redirects=False) as client:
        return list(
            await asyncio.gather(*(quote_one(c, parcel, client, env, timeout, store, budget) for c in carriers))
        )
