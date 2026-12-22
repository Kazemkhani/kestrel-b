"""Silah's events: one small JSON object per scan, language choice, tap or seller confirmation (docs/CONTRACT.md section 5).

Where they go:
- online: gs://$SILAH_EVENTS_BUCKET/events/<YYYY-MM-DD>/<HHMMSS>-<random>.json
- OFFLINE=1, or no bucket set: var/events/<YYYY-MM-DD>/<HHMMSS>-<random>.json (gitignored), or the folder
  named in SILAH_EVENTS_DIR (tests)

Writing never stops a page: a failed write is counted in write_failures() and the page is served as usual.
Every event is checked before it is written (valid() below, the same rules as contract/check.py
check_event(), which tests/server/test_live_flow.py runs on every event the server writes); a malformed one is
dropped and counted, never stored. The server does not import contract/: that package imports onboard/,
which is not in the image. Nothing personal is kept: no IP address, no user agent, no phone number.

Reading (for the seller's page and /api/live) lists the store and keeps every event already read in memory,
so each file is downloaded once; a fresh list is taken at most every READ_TTL_SECONDS.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UAE = timezone(timedelta(hours=4))
PREFIX = "events/"
READ_TTL_SECONDS = 10
clock = lambda: datetime.now(UAE)  # noqa: E731 - replaced in tests

KEYS = ("event_id", "ts", "type", "sticker", "seller_code", "product_id", "lang", "emirate", "visitor",
        "order_code", "confirm", "team_device", "fixture")
TYPES = {"scan", "lang", "emirate", "tap", "confirm"}
LANGS = {"ar", "en", "hi", "ur", "ml", "ru", "zh", "tl"}
EMIRATES = {"al_dhafra", "abu_dhabi", "dubai", "sharjah", "ajman", "uaq", "rak", "fujairah", "outside_uae"}
CONFIRMS = {"received", "answered", "sold"}
STICKER = re.compile(r"^[0-9]{3}$")
SELLER_CODE = re.compile(r"^S-[0-9]{2}$")
ORDER_CODE = re.compile(r"^S[0-9]{2}-[2-9A-HJ-NP-Z]{6}$")
UAE_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+04:00$")

_lock = threading.Lock()
_failures = {"write": 0, "invalid": 0}
_seen: dict[str, dict] = {}  # storage name -> event, for everything read or written by this process
_listed = {"at": 0.0}


def offline() -> bool:
    return os.environ.get("OFFLINE") == "1"


def bucket_name() -> str | None:
    return None if offline() else (os.environ.get("SILAH_EVENTS_BUCKET") or None)


def local_dir() -> Path:
    return Path(os.environ.get("SILAH_EVENTS_DIR") or ROOT / "var" / "events")


def make(kind: str, sticker: str, seller_code: str | None, *, product_id: str | None = None,
         lang: str | None = None, emirate: str | None = None, visitor: str | None = None,
         order_code: str | None = None, confirm: str | None = None, team_device: bool = False,
         fixture: bool = False, now: datetime | None = None) -> dict:
    """One event in the contract's shape (every key present, in the contract's order)."""
    ts = (now or clock()).astimezone(UAE).isoformat(timespec="seconds")
    return {
        "event_id": secrets.token_hex(8),
        "ts": ts,
        "type": kind,
        "sticker": sticker,
        "seller_code": seller_code,
        "product_id": product_id,
        "lang": lang,
        "emirate": emirate,
        "visitor": visitor,
        "order_code": order_code,
        "confirm": confirm,
        "team_device": team_device,
        "fixture": fixture,
    }


def valid(e: dict) -> bool:
    """The contract's event rules (docs/CONTRACT.md section 5), as contract/check.py check_event() has them."""
    return (
        isinstance(e, dict)
        and tuple(e) == KEYS
        and isinstance(e["event_id"], str) and re.fullmatch(r"[0-9a-f]{16}", e["event_id"]) is not None
        and isinstance(e["ts"], str) and UAE_TS.match(e["ts"]) is not None
        and e["type"] in TYPES
        and isinstance(e["sticker"], str) and STICKER.match(e["sticker"]) is not None
        and (e["seller_code"] is None or (isinstance(e["seller_code"], str) and SELLER_CODE.match(e["seller_code"]) is not None))
        and (e["lang"] is None or e["lang"] in LANGS)
        and (e["emirate"] is None or e["emirate"] in EMIRATES)
        and (e["order_code"] is None or (isinstance(e["order_code"], str) and ORDER_CODE.match(e["order_code"]) is not None))
        and (e["type"] not in ("tap", "confirm") or e["order_code"] is not None)
        and (e["confirm"] is None or e["confirm"] in CONFIRMS)
        and (e["type"] != "confirm" or e["confirm"] is not None)
        and isinstance(e["team_device"], bool) and isinstance(e["fixture"], bool)
        and (e["visitor"] is None or isinstance(e["visitor"], str))
    )


def _name(event: dict) -> str:
    day, time_part = event["ts"][:10], event["ts"][11:19].replace(":", "")
    return f"{PREFIX}{day}/{time_part}-{event['event_id']}.json"


def record(kind: str, sticker: str, seller_code: str | None, **fields) -> dict | None:
    """Make, check and store one event. Returns it, or None if it was refused or could not be written."""
    event = make(kind, sticker, seller_code, **fields)
    if not valid(event):
        with _lock:
            _failures["invalid"] += 1
        return None
    name = _name(event)
    body = json.dumps(event, ensure_ascii=False, sort_keys=False) + "\n"
    try:
        bucket = bucket_name()
        if bucket:
            from google.cloud import storage  # imported only when the cloud is used

            storage.Client().bucket(bucket).blob(name).upload_from_string(body, content_type="application/json")
        else:
            path = local_dir() / name.removeprefix(PREFIX)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(path)
    except Exception:  # noqa: BLE001 - an event that cannot be written never breaks the page
        with _lock:
            _failures["write"] += 1
        return None
    with _lock:
        _seen[name] = event
    return event


def _list_names() -> list[str]:
    bucket = bucket_name()
    if bucket:
        from google.cloud import storage

        return [b.name for b in storage.Client().list_blobs(bucket, prefix=PREFIX) if b.name.endswith(".json")]
    base = local_dir()
    if not base.is_dir():
        return []
    return [PREFIX + p.relative_to(base).as_posix() for p in base.rglob("*.json")]


def _read(name: str) -> dict | None:
    bucket = bucket_name()
    if bucket:
        from google.cloud import storage

        text = storage.Client().bucket(bucket).blob(name).download_as_text()
    else:
        text = (local_dir() / name.removeprefix(PREFIX)).read_text(encoding="utf-8")
    event = json.loads(text)
    return event if valid(event) else None


def all_events() -> list[dict]:
    """Every stored event, oldest first. On a storage failure, what this process already knows."""
    now = time.monotonic()
    if now - _listed["at"] >= READ_TTL_SECONDS:
        try:
            names = _list_names()
            from concurrent.futures import ThreadPoolExecutor

            def load(name: str) -> None:
                try:
                    event = _read(name)
                except Exception:  # noqa: BLE001 - one unreadable file never hides the others
                    return
                if event is not None:
                    with _lock:
                        _seen[name] = event

            with ThreadPoolExecutor(16) as pool:  # one by one, a few hundred files take longer than a request may
                list(pool.map(load, [n for n in names if n not in _seen]))
            _listed["at"] = now
        except Exception:  # noqa: BLE001 - the store could not be listed: answer from memory
            pass
    with _lock:
        return sorted(_seen.values(), key=lambda e: e["ts"])  # stable: same-second events keep their order


def write_failures() -> dict[str, int]:
    with _lock:
        return dict(_failures)


def reset() -> None:
    """Forget everything held in memory (tests)."""
    with _lock:
        _seen.clear()
        _failures.update(write=0, invalid=0)
    _listed["at"] = 0.0
