"""Every shipping test starts clean: no real key from the shell, an empty cache, no saved tokens."""

from __future__ import annotations

import pytest

from shipping import quote
from shipping.carriers import ALL
from shipping.carriers.fedex import FedEx
from shipping.carriers.ups import UPS


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    """No real key from the developer's shell, an empty cache and no saved tokens."""
    for carrier in ALL:
        for name in carrier.env:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("OFFLINE", raising=False)
    monkeypatch.setenv("SILAH_SHIP_QUOTE", "1")  # the page is switched off on the site (test_ship_route.py)
    quote.CACHE.clear()
    quote.BUDGET.clear()
    FedEx.tokens.clear()
    UPS.tokens.clear()
    yield
    quote.CACHE.clear()
    quote.BUDGET.clear()
    FedEx.tokens.clear()
    UPS.tokens.clear()
