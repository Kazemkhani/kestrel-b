"""Example carrier responses kept in shipping/fixtures/, for tests and an offline demo.

Each file holds {"about", "recorded", "http_status", "body"}. The body goes
through the carrier's own parse(), so a fixture tests the same code a live
answer does. coverage.json (stand-in, invented) says which towns get the
not-available example. A parcel to a neighbouring country gets ok_abroad.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from shipping.carriers.base import Carrier
from shipping.models import FIXTURE, Quote
from shipping.places import Parcel

FOLDER = Path(__file__).resolve().parent / "fixtures"


@lru_cache(maxsize=None)
def load(carrier_key: str, name: str) -> tuple[int, Any]:
    doc = json.loads((FOLDER / carrier_key / f"{name}.json").read_text(encoding="utf-8"))
    return int(doc["http_status"]), doc["body"]


@lru_cache(maxsize=1)
def coverage() -> dict[str, frozenset[str]]:
    doc = json.loads((FOLDER / "coverage.json").read_text(encoding="utf-8"))
    return {k: frozenset(v) for k, v in doc["not_available"].items()}


def answer(carrier: Carrier, parcel: Parcel) -> Quote:
    if parcel.town in coverage().get(carrier.key, frozenset()):
        name = "not_available"
    else:
        name = "ok_abroad" if parcel.international else "ok"
    status, body = load(carrier.key, name)
    return carrier.parse(status, body, FIXTURE)
