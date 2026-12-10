"""A small in-memory cache of carrier answers, so repeat questions do not call the sandbox again.

Only usable answers (a price, or "not available") are kept, for 15 minutes.
Timeouts and errors are not kept, so the next visitor asks again. The cache
holds at most MAX_ITEMS answers and drops the oldest first.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable

from shipping.models import NOT_AVAILABLE, OK, Quote

TTL_SECONDS = 15 * 60
MAX_ITEMS = 2048


class QuoteCache:
    def __init__(self, ttl: float = TTL_SECONDS, max_items: int = MAX_ITEMS, clock: Callable[[], float] = time.monotonic):
        self.ttl = ttl
        self.max_items = max_items
        self.clock = clock
        self._items: OrderedDict[Hashable, tuple[float, Quote]] = OrderedDict()

    def get(self, key: Hashable) -> Quote | None:
        hit = self._items.get(key)
        if hit is None:
            return None
        stored_at, quote = hit
        if self.clock() - stored_at >= self.ttl:
            del self._items[key]
            return None
        return quote.as_cached()

    def put(self, key: Hashable, quote: Quote) -> None:
        if quote.status not in (OK, NOT_AVAILABLE):
            return
        self._items[key] = (self.clock(), quote)
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        self._items.clear()
