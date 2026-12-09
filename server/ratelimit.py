"""Tap counting limits, in memory (pack 05-ARCHITECTURE.md section 9).

A limit decides only whether a tap is counted (and, from WP-14, logged as an
event). It never stops a page: a visitor over a limit still sees the order
text and the button.

- A visitor with a correctly signed cookie at least 30 seconds old
  (server/visitor.py) is counted at most VISITOR_LIMIT times a minute, and all
  such taps on one sticker at most SIGNED_STICKER_LIMIT times a minute, so
  many fresh ids cannot inflate the count without bound.
- Taps with no cookie or a bad signature share a small bucket per sticker,
  UNSIGNED_LIMIT a minute, kept apart, so they can never use up the quota
  that signed visitors depend on.

No IP address is read or kept (pack 04 section 8). Memory is bounded: each
limiter keeps at most max_keys keys (least recently seen forgotten first) and
at most `limit` timestamps per key, inside a sliding window. Counts live in
one process, which is why Silah runs with minimum and maximum instances 1. A
coarse network limit belongs at the edge (Cloud Run or a load balancer).

Suppression is never silent: every tap not counted because a limit was hit
is itself counted per sticker with its reason (not_counted()), and the
funnel shows it as "taps not counted (limit reached): N".
"""

from __future__ import annotations

import time
from collections import Counter, OrderedDict, deque

VISITOR_LIMIT = 30
UNSIGNED_LIMIT = 60
SIGNED_STICKER_LIMIT = 300
WINDOW_SECONDS = 60.0


class Limiter:
    def __init__(self, limit: int, window: float = WINDOW_SECONDS, max_keys: int = 10_000, clock=time.monotonic):
        self.limit, self.window, self.max_keys, self.clock = limit, window, max_keys, clock
        self._hits: OrderedDict[str, deque] = OrderedDict()

    def _window(self, key: str) -> deque:
        now = self.clock()
        hits = self._hits.get(key)
        if hits is None:
            hits = self._hits[key] = deque()
        self._hits.move_to_end(key)
        while hits and now - hits[0] >= self.window:
            hits.popleft()
        while len(self._hits) > self.max_keys:
            self._hits.popitem(last=False)
        return hits

    def has_room(self, key: str) -> bool:
        """True if one more hit fits, without spending it."""
        return len(self._window(key)) < self.limit

    def allow(self, key: str) -> bool:
        hits = self._window(key)
        if len(hits) >= self.limit:
            return False
        hits.append(self.clock())
        return True

    def size(self) -> int:
        return len(self._hits)

    def hits(self, key: str) -> int:
        return len(self._hits.get(key, ()))

    def reset(self) -> None:
        self._hits.clear()


_signed = Limiter(VISITOR_LIMIT, max_keys=10_000)
_unsigned = Limiter(UNSIGNED_LIMIT, max_keys=200)
_signed_stickers = Limiter(SIGNED_STICKER_LIMIT, max_keys=200)


# sticker -> reason -> taps not counted. Bounded: the server passes only valid
# sticker numbers (at most 71) and there are three reasons.
_not_counted: dict[str, Counter] = {}


def _refuse(sticker: str, reason: str) -> bool:
    _not_counted.setdefault(sticker, Counter())[reason] += 1
    return False


def count_tap(sticker: str, visitor_id: str | None) -> bool:
    """True if this tap should be counted. visitor_id is a verified, aged id, or None.

    The shared sticker cap is checked first, so a full cap never spends the
    visitor's own quota. Every refusal is recorded with its reason."""
    if visitor_id is None:
        return _unsigned.allow(sticker) or _refuse(sticker, "unsigned_limit")
    if not _signed_stickers.has_room(sticker):
        return _refuse(sticker, "sticker_limit")
    if not _signed.allow(visitor_id):
        return _refuse(sticker, "visitor_limit")
    _signed_stickers.allow(sticker)
    return True


def not_counted() -> dict[str, dict[str, int]]:
    """Taps not counted because a limit was hit, per sticker and reason (for the funnel, WP-14)."""
    return {sticker: dict(reasons) for sticker, reasons in sorted(_not_counted.items())}


def reset() -> None:
    _signed.reset()
    _unsigned.reset()
    _signed_stickers.reset()
    _not_counted.clear()
