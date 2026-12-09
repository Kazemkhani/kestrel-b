"""Rate limits on taps (pack 05-ARCHITECTURE.md section 9): in memory, bounded, no IP address."""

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


def test_memory_is_bounded_by_max_keys():
    limiter = Limiter(limit=5, window=60, max_keys=1000, clock=Clock())
    for i in range(20_000):
        limiter.allow(f"visitor-{i}")
    assert limiter.size() <= 1000
