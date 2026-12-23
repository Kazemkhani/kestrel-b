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

import threading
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
        self._lock = threading.RLock()  # pages run in a thread pool: check-then-add must not interleave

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
        with self._lock:
            return len(self._window(key)) < self.limit

    def allow(self, key: str) -> bool:
        with self._lock:
            hits = self._window(key)
            if len(hits) >= self.limit:
                return False
            hits.append(self.clock())
            return True

    def refund(self, key: str) -> None:
        """Give back the newest hit, for a request that was refused after its place was taken."""
        with self._lock:
            hits = self._hits.get(key)
            if hits:
                hits.pop()

    def size(self) -> int:
        return len(self._hits)

    def hits(self, key: str) -> int:
        return len(self._hits.get(key, ()))

    def reset(self) -> None:
        with self._lock:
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
    reset_orders()
    _signed.reset()
    _unsigned.reset()
    _signed_stickers.reset()
    _not_counted.clear()


# ---------- Buyers' requests on "call me through Silah" shops (docs/PHONE-ROUTE.md P2) ----------
# A request is refused (never stored) over a limit; unlike a tap it needs a signed, aged visitor cookie.
ORDER_VISITOR_PER_MINUTE = 3
ORDER_VISITOR_PER_DAY = 10
ORDER_SELLER_PER_HOUR = 60

ORDER_ATTEMPTS_PER_MINUTE = 20  # tries, refused ones included: a refused request still costs storage reads

_order_attempts = Limiter(ORDER_ATTEMPTS_PER_MINUTE, window=60.0, max_keys=10_000)
_order_minute = Limiter(ORDER_VISITOR_PER_MINUTE, window=60.0, max_keys=10_000)
_order_day = Limiter(ORDER_VISITOR_PER_DAY, window=86_400.0, max_keys=10_000)
_order_seller = Limiter(ORDER_SELLER_PER_HOUR, window=3_600.0, max_keys=200)


_reserving = threading.Lock()


def reserve_order(seller_code: str, visitor_id: str | None) -> str | None:
    """Take one place in every order limit at once. None if taken, else why not: no_visitor, attempt_limit,
    seller_limit, visitor_limit (this minute) or day_limit (then nothing is held). Taking the place before the request is stored means
    requests arriving together cannot all pass the same check. A request that is then refused gives its place
    back with refund_order(), so only a stored request spends the quota."""
    if visitor_id is None:
        return "no_visitor"
    if not _order_attempts.allow(visitor_id):
        return "attempt_limit"
    with _reserving:
        if not _order_seller.has_room(seller_code):
            return "seller_limit"
        if not _order_day.has_room(visitor_id):
            return "day_limit"
        if not _order_minute.has_room(visitor_id):
            return "visitor_limit"
        _order_minute.allow(visitor_id)
        _order_day.allow(visitor_id)
        _order_seller.allow(seller_code)
    return None


def refund_order(seller_code: str, visitor_id: str) -> None:
    with _reserving:
        _order_minute.refund(visitor_id)
        _order_day.refund(visitor_id)
        _order_seller.refund(seller_code)


# A coarse limit on new visitor cookies per network address, so one client cannot mint identities without end.
# The address is hashed and held only in memory, never written (pack 04 section 8).
MINTS_PER_MINUTE = 120
_mints = Limiter(MINTS_PER_MINUTE, window=60.0, max_keys=5_000)


def allow_mint(address: str | None) -> bool:
    import hashlib

    key = hashlib.sha256((address or "unknown").encode()).hexdigest()[:16]
    return _mints.allow(key)


def reset_orders() -> None:
    _mints.reset()
    _order_attempts.reset()
    _order_minute.reset()
    _order_day.reset()
    _order_seller.reset()
