"""The one answer shape every carrier adapter returns."""

from __future__ import annotations

from dataclasses import dataclass, replace

# status values
OK = "ok"
NOT_AVAILABLE = "not_available"  # the carrier says it does not serve this town or route
TIMEOUT = "timeout"  # no answer within the time limit
ERROR = "error"  # an answer we could not use (bad keys, outage, unknown shape)

# source values
SANDBOX = "sandbox"  # asked the carrier's test system just now
FIXTURE = "fixture"  # an example response kept in shipping/fixtures/


@dataclass(frozen=True)
class Quote:
    carrier: str
    status: str
    source: str
    price_aed: float | None = None
    days_min: int | None = None
    days_max: int | None = None
    service: str | None = None
    cached: bool = False

    def as_cached(self) -> "Quote":
        return replace(self, cached=True)


def not_available(carrier: str, source: str) -> Quote:
    return Quote(carrier=carrier, status=NOT_AVAILABLE, source=source)


def failed(carrier: str, source: str, status: str = ERROR) -> Quote:
    return Quote(carrier=carrier, status=status, source=source)
