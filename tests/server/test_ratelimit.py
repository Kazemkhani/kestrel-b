"""Tap counting limits (pack 05-ARCHITECTURE.md section 9): in memory, bounded, no IP address.
A limit only decides whether a tap is counted; it never stops a page."""

from server import ratelimit
from server.ratelimit import Limiter


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_allows_up_to_the_limit_then_refuses_until_the_window_passes():
    clock = Clock()
    limiter = Limiter(limit=3, window=60, max_keys=100, clock=clock)
    assert [limiter.allow("v1") for _ in range(4)] == [True, True, True, False]
    clock.now += 61
    assert limiter.allow("v1") is True


def test_keys_are_counted_separately():
    limiter = Limiter(limit=1, window=60, max_keys=100, clock=Clock())
    assert limiter.allow("a") and limiter.allow("b")
    assert not limiter.allow("a")


def test_memory_is_bounded_by_max_keys_and_by_the_limit():
    limiter = Limiter(limit=5, window=60, max_keys=1000, clock=Clock())
    for i in range(20_000):
        limiter.allow(f"visitor-{i}")
    for _ in range(500):
        limiter.allow("busy")
    assert limiter.size() <= 1000
    assert limiter.hits("busy") <= 5


def test_unsigned_taps_never_use_the_quota_of_signed_visitors():
    ratelimit.reset()
    for _ in range(10_000):
        ratelimit.count_tap("000", None)
    assert ratelimit.count_tap("000", "0123456789abcdef") is True


def test_a_signed_visitor_is_counted_at_most_30_times_a_minute():
    ratelimit.reset()
    counted = [ratelimit.count_tap("000", "0123456789abcdef") for _ in range(40)]
    assert counted.count(True) == ratelimit.VISITOR_LIMIT == 30


def test_signed_taps_on_one_sticker_have_a_ceiling_that_fresh_ids_cannot_pass():
    ratelimit.reset()
    counted = [ratelimit.count_tap("000", f"{i:016x}") for i in range(ratelimit.SIGNED_STICKER_LIMIT + 100)]
    assert counted.count(True) == ratelimit.SIGNED_STICKER_LIMIT
    assert ratelimit.count_tap("000", None) is True  # the unsigned bucket is separate
    assert ratelimit.count_tap("001", "ffffffffffffffff") is True  # other stickers are separate
