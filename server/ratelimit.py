"""Rate limits on taps, in memory (pack 05-ARCHITECTURE.md section 9).

At most VISITOR_LIMIT taps a minute from one visitor id, and a coarse ceiling
of STICKER_LIMIT taps a minute on one sticker (taps without a visitor id
count only here). No IP address is read or kept: the application stores no
IP address (pack 04 section 8). Memory is bounded: each limiter keeps at most
max_keys keys and forgets the least recently seen first. Counts live in one
process, which is why Silah runs with minimum and maximum instances 1.
"""

from __future__ import annotations

import re
import time
from collections import OrderedDict, deque

VISITOR_LIMIT = 30
STICKER_LIMIT = 300
WINDOW_SECONDS = 60.0
VISITOR_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class Limiter:
    def __init__(self, limit: int, window: float = WINDOW_SECONDS, max_keys: int = 10_000, clock=time.monotonic):
        self.limit, self.window, self.max_keys, self.clock = limit, window, max_keys, clock
        self._hits: OrderedDict[str, deque] = OrderedDict()

    def allow(self, key: str) -> bool:
        now = self.clock()
        hits = self._hits.get(key)
        if hits is None:
            hits = self._hits[key] = deque()
        self._hits.move_to_end(key)
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        while len(self._hits) > self.max_keys:
            self._hits.popitem(last=False)
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def size(self) -> int:
        return len(self._hits)

    def reset(self) -> None:
        self._hits.clear()


_visitors = Limiter(VISITOR_LIMIT)
_stickers = Limiter(STICKER_LIMIT, max_keys=200)


def visitor_id(value: str | None) -> str | None:
    """A visitor id from the page, or None if absent or not the expected shape."""
    return value if value and VISITOR_ID.match(value) else None


def allow_tap(sticker: str, visitor: str | None) -> bool:
    if visitor is not None and not _visitors.allow(visitor):
        return False
    return _stickers.allow(sticker)


def reset() -> None:
    _visitors.reset()
    _stickers.reset()
