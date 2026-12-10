"""What every carrier adapter has in common.

An adapter has two halves:
- ask(): sends one rate request to the carrier's sandbox and returns
  (HTTP status, decoded body). It is the only part that touches the network.
- parse(): turns (HTTP status, body) into a Quote. It is pure, so the same
  code reads a live sandbox answer and a recorded fixture.

Keys come from environment variables at call time and are never stored in a
Quote, never put in an exception message and never logged.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import logging
import re
import time
from collections.abc import Mapping
from typing import Any

import httpx

from shipping.models import ERROR, NOT_AVAILABLE, OK, Quote
from shipping.places import Parcel

# Words carriers use when a town or route is outside their service area.
NO_SERVICE = re.compile(
    r"not (available|serviced|served|covered)|no service|unavailable between|"
    r"does not serve|outside (the |our )?service area|not in (the |our )?service area",
    re.I,
)


class Carrier:
    key: str = ""
    name: str = ""
    env: tuple[str, ...] = ()
    host: str = ""  # the sandbox host; adapters never talk to production

    def creds(self, environ: Mapping[str, str]) -> dict[str, str] | None:
        """The carrier's keys from the environment, or None if any is missing."""
        values = {name: environ.get(name, "").strip() for name in self.env}
        return values if all(values.values()) else None

    async def ask(self, client: httpx.AsyncClient, parcel: Parcel, creds: dict[str, str]) -> tuple[int, Any]:
        raise NotImplementedError

    def parse(self, status: int, body: Any, source: str) -> Quote:
        raise NotImplementedError

    # helpers for the subclasses

    def ok(self, source: str, price: float, days_min: int | None, days_max: int | None, service: str | None) -> Quote:
        return Quote(
            carrier=self.name,
            status=OK,
            source=source,
            price_aed=round(float(price), 2),
            days_min=days_min,
            days_max=days_max if days_max is not None else days_min,
            service=service,
        )

    def none_here(self, source: str) -> Quote:
        return Quote(carrier=self.name, status=NOT_AVAILABLE, source=source)

    def unusable(self, source: str) -> Quote:
        return Quote(carrier=self.name, status=ERROR, source=source)


def decode(response: httpx.Response) -> tuple[int, Any]:
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, None


def to_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 and number == number and number != float("inf") else None


def to_int(value: Any) -> int | None:
    number = to_float(value)
    return int(number) if number is not None and number == int(number) else None


def as_list(value: Any) -> list:
    """Some carriers send one item as an object and several as a list."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def ship_date(today: dt.date | None = None) -> dt.date:
    """The planned pickup day: tomorrow, moved past a Saturday or Sunday."""
    day = (today or dt.date.today()) + dt.timedelta(days=1)
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    return day


class TokenCache:
    """OAuth tokens, kept until a minute before they expire.

    Keyed by a hash of the client id and secret, so the keys themselves are
    not held as dictionary keys.
    """

    def __init__(self) -> None:
        self._tokens: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _key(client_id: str, secret: str) -> str:
        return hashlib.sha256(f"{client_id}\0{secret}".encode()).hexdigest()

    def get(self, client_id: str, secret: str) -> str | None:
        hit = self._tokens.get(self._key(client_id, secret))
        if hit and hit[1] > time.monotonic():
            return hit[0]
        return None

    def put(self, client_id: str, secret: str, token: str, expires_in: Any) -> None:
        seconds = to_float(expires_in) or 600.0
        self._tokens[self._key(client_id, secret)] = (token, time.monotonic() + max(seconds - 60, 30))

    def clear(self) -> None:
        self._tokens.clear()


class TokenRefused(RuntimeError):
    """The carrier did not give an OAuth token. Carries no key or response text."""


# httpx logs each request URL at INFO. DHL needs the account number in the
# query string, so blank it out of any httpx log line before it is written.
SECRET_QUERY = re.compile(r"(accountNumber=)[^&\s\"']+", re.I)


class RedactQuery(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            text = record.getMessage()
        except Exception:  # noqa: BLE001 - a broken record is left to the logging module
            return True
        if SECRET_QUERY.search(text):
            record.msg, record.args = SECRET_QUERY.sub(r"\1REDACTED", text), ()
        return True


def redact_httpx_logs() -> None:
    log = logging.getLogger("httpx")
    if not any(isinstance(f, RedactQuery) for f in log.filters):
        log.addFilter(RedactQuery())
