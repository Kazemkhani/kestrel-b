"""GET /api/live: counts only, for the console and the arcs map (docs/CONTRACT.md section 5).

Scans and taps from real stickers in the evidence period, per seller and per emirate. Stand-in events
(sticker 000, fixture true) and team-device events are never counted. Stickers 090 to 099 are the hall demo:
they are counted apart under `demo` and never added to the evidence. No visitor id, no order code, no number.
Cached for CACHE_SECONDS.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from server import events

UAE = timezone(timedelta(hours=4))
PERIOD_FROM = "2026-12-12"
CACHE_SECONDS = 10
_cache: dict = {"at": -1e9, "body": None}


def is_demo(sticker: str) -> bool:
    return sticker.isdigit() and 90 <= int(sticker) <= 99


def build(all_events: list[dict], now: datetime | None = None) -> dict:
    kept = [e for e in all_events if not e["team_device"] and not e["fixture"] and e["ts"][:10] >= PERIOD_FROM]
    real = [e for e in kept if not is_demo(e["sticker"])]
    demo = [e for e in kept if is_demo(e["sticker"])]

    def unique_scans(rows):
        return len({e["visitor"] or e["event_id"] for e in rows if e["type"] == "scan"})

    by_seller: dict[str, dict] = {}
    for code in sorted({e["seller_code"] for e in real if e["seller_code"]}):
        mine = [e for e in real if e["seller_code"] == code]
        by_seller[code] = {"scans": unique_scans(mine), "taps": sum(1 for e in mine if e["type"] == "tap")}
    emirates = Counter(e["emirate"] for e in real if e["type"] == "emirate" and e["emirate"])
    last_demo_emirate = next((e["emirate"] for e in reversed(demo) if e["type"] == "emirate" and e["emirate"]), None)
    return {
        "as_of": (now or datetime.now(UAE)).isoformat(timespec="seconds"),
        "fixture": False,
        "period_from": PERIOD_FROM,
        "scans": unique_scans(real),
        "taps": sum(1 for e in real if e["type"] == "tap"),
        "by_seller": by_seller,
        "by_emirate": dict(sorted(emirates.items())),
        "demo": {"scans": unique_scans(demo), "taps": sum(1 for e in demo if e["type"] == "tap"),
                 "last_emirate": last_demo_emirate},
    }


def snapshot() -> dict:
    now = time.monotonic()
    if _cache["body"] is None or now - _cache["at"] >= CACHE_SECONDS:
        _cache["body"], _cache["at"] = build(events.all_events()), now
    return _cache["body"]


def reset() -> None:
    _cache["at"], _cache["body"] = -1e9, None
