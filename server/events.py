"""Silah's events: one small JSON object per scan, language choice, tap or seller confirmation (docs/CONTRACT.md section 5).

Where they go:
- online: gs://$SILAH_EVENTS_BUCKET/events/<YYYY-MM-DD>/<HHMMSS>-<random>.json
- OFFLINE=1, or no bucket set: var/events/<YYYY-MM-DD>/<HHMMSS>-<random>.json (gitignored), or the folder
  named in SILAH_EVENTS_DIR (tests)

Writing never stops a page: a page waits at most WRITE_WAIT for the write and then goes on while it finishes, and a
failed write is logged, counted in write_failures(), and the page is served as usual.
Every event is checked before it is written (valid() below, the same rules as contract/check.py
check_event(), which tests/server/test_live_flow.py runs on every event the server writes); a malformed one is
dropped and counted, never stored. The server does not import contract/: that package imports onboard/,
which is not in the image. Nothing personal is kept: no IP address, no user agent, no phone number.

Reading (for the seller's page and /api/live) lists the store and keeps every event already read in memory,
so each file is downloaded once; a fresh list is taken at most every READ_TTL_SECONDS. An order never needs all of
that: which shops a visitor has opened is kept apart (view()), and after a restart look_back() reads only the newest
events until it finds this visitor's, never more than LOOK_BACK_MAX.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server import cloud, held

log = logging.getLogger("silah.events")
ROOT = Path(__file__).resolve().parent.parent
UAE = timezone(timedelta(hours=4))
PREFIX = "events/"
READ_TTL_SECONDS = 10
WRITE_WAIT = 0.25  # a page waits this long for its own event to be stored, then goes on without it
PENDING_MAX = 500  # writes still running; past this storage is down, not slow, and the event is counted as failed
READERS = 16
LOOK_BACK_MAX = 320
LOOK_BACK_SECONDS = 3.0
VIEWS_MAX = 20_000
clock = lambda: datetime.now(UAE)  # noqa: E731 - replaced in tests

KEYS = ("event_id", "ts", "type", "sticker", "seller_code", "product_id", "lang", "emirate", "visitor",
        "order_code", "confirm", "team_device", "fixture")
TYPES = {"scan", "lang", "emirate", "tap", "confirm"}
LANGS = {"ar", "en", "hi", "ur", "ml", "ru", "zh", "tl"}
EMIRATES = {"al_dhafra", "abu_dhabi", "dubai", "sharjah", "ajman", "uaq", "rak", "fujairah", "outside_uae"}
CONFIRMS = {"received", "answered", "sold"}
STICKER = re.compile(r"^[0-9]{3}$")
SELLER_CODE = re.compile(r"^S-[0-9]{2}$")
ORDER_CODE = re.compile(r"^S[0-9]{2}-[2-9A-HJ-NP-Z]{6}\Z")
UAE_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+04:00$")

_lock = threading.Lock()
_failures = {"write": 0, "invalid": 0}
_seen: dict[str, dict] = {}  # storage name -> event, for everything read or written by this process
_listed = {"at": 0.0}
_views: OrderedDict[str, dict[str, str]] = OrderedDict()  # visitor -> {"first": ts, seller code: ts of the first view}
_pending: set[Future] = set()
_writers = ThreadPoolExecutor(8, thread_name_prefix="silah-event")
_reads = held.Reads()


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
    _remember(name, event)
    bucket = bucket_name()
    if not bucket:
        return event if _write(None, name, body) else None
    with _lock:
        full = len(_pending) >= PENDING_MAX
    if full:
        _write_failed(name, "too many writes are still waiting")
        return None
    job = _writers.submit(_write, bucket, name, body)
    with _lock:
        _pending.add(job)
    job.add_done_callback(_done)
    done, _ = wait([job], WRITE_WAIT)
    return None if done and not job.result() else event


def _done(job: Future) -> None:
    with _lock:
        _pending.discard(job)


def _write(bucket: str | None, name: str, body: str) -> bool:
    try:
        if bucket:
            cloud.create(bucket, name, body)
        else:
            path = local_dir() / name.removeprefix(PREFIX)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(path)
    except Exception as exc:  # noqa: BLE001 - an event that cannot be written never breaks the page
        _write_failed(name, type(exc).__name__)
        return False
    return True


def _write_failed(name: str, why: str) -> None:
    with _lock:
        _failures["write"] += 1
        _seen.pop(name, None)  # not stored, so not counted; that this visitor opened the shop is still known
    log.warning("an event was not stored (%s)", why)


def flush(seconds: float = 8.0) -> int:
    """Wait for the writes still running (the server is stopping). Returns how many did not finish."""
    with _lock:
        jobs = list(_pending)
    return len(wait(jobs, seconds).not_done)


def _remember(name: str, event: dict) -> None:
    with _lock:
        _seen[name] = event
    if event.get("visitor"):
        kind = event["seller_code"] if event["type"] in ("scan", "tap") else None
        note_view(event["visitor"], kind, event["ts"])


def note_view(visitor: str, seller_code: str | None, ts: str | None = None) -> None:
    """This visitor was here, and (with a seller code) opened her shop. The earliest time is kept."""
    ts = ts or clock().astimezone(UAE).isoformat(timespec="seconds")
    with _lock:
        seen = _views.setdefault(visitor, {})
        for key in ("first", seller_code):
            if key is not None and ts < seen.get(key, "~"):
                seen[key] = ts
        _views.move_to_end(visitor)
        while len(_views) > VIEWS_MAX:
            _views.popitem(last=False)


def view(visitor: str) -> dict[str, str]:
    """{"first": when this visitor was first seen, seller code: when they first opened her shop}, as far as known."""
    with _lock:
        return dict(_views.get(visitor) or {})


def look_back(found) -> None:
    """After a restart: read the newest stored events, a few at a time, until found() is true. Bounded in number and
    in time, so an order never waits for every event ever written. Never raises."""
    until = time.monotonic() + LOOK_BACK_SECONDS
    left = LOOK_BACK_MAX
    try:
        for days in (0, 1):
            day = f"{PREFIX}{(clock().astimezone(UAE) - timedelta(days=days)):%Y-%m-%d}/"
            with _lock:
                known = set(_seen)
            todo = sorted((n for n in _list_names(day) if n not in known), reverse=True)[:left]
            for i in range(0, len(todo), READERS):
                if found() or time.monotonic() > until:
                    return
                _load(todo[i:i + READERS])
            left -= len(todo)
            if found() or left <= 0 or time.monotonic() > until:
                return
    except Exception as exc:  # noqa: BLE001 - the caller asks the visitor to wait a moment instead
        log.warning("the newest events could not be read (%s)", type(exc).__name__)


def _list_names(prefix: str = PREFIX) -> list[str]:
    bucket = bucket_name()
    if bucket:
        return [n for n in cloud.listing(bucket, prefix) if n.endswith(".json")]
    base = local_dir()
    if not base.is_dir():
        return []
    names = (PREFIX + p.relative_to(base).as_posix() for p in base.rglob("*.json"))
    return [n for n in names if n.startswith(prefix)]


def _read(name: str) -> dict | None:
    bucket = bucket_name()
    if bucket:
        text, _ = cloud.read(bucket, name)
    else:
        text = (local_dir() / name.removeprefix(PREFIX)).read_text(encoding="utf-8")
    event = json.loads(text) if text else None
    return event if event is not None and valid(event) else None


def _load(names: list[str]) -> None:
    def load(name: str) -> None:
        try:
            event = _read(name)
        except Exception:  # noqa: BLE001 - one unreadable file never hides the others
            return
        if event is not None:
            _remember(name, event)

    if names:
        with ThreadPoolExecutor(READERS) as pool:  # one by one, a few hundred files take longer than a request may
            list(pool.map(load, names))


def _refresh() -> None:
    try:
        with _lock:
            known = set(_seen)
        _load([n for n in _list_names() if n not in known])
        _listed["at"] = time.monotonic()
    except Exception as exc:
        _listed["at"] = time.monotonic() - READ_TTL_SECONDS + held.RETRY_AFTER  # not on every request while it is down
        log.warning("the events could not be listed (%s); counts come from memory", type(exc).__name__)


def all_events() -> list[dict]:
    """Every stored event, oldest first. On a storage failure, what this process already knows."""
    if time.monotonic() - _listed["at"] >= READ_TTL_SECONDS:
        if bucket_name():
            wait([_reads.start("all", _refresh)], held.PAGE_WAIT if _listed["at"] else held.FIRST_WAIT)
        else:
            _refresh()
    with _lock:
        return sorted(_seen.values(), key=lambda e: e["ts"])  # stable: same-second events keep their order


def write_failures() -> dict[str, int]:
    with _lock:
        return dict(_failures)


def reset() -> None:
    """Forget everything held in memory (tests)."""
    with _lock:
        _seen.clear()
        _views.clear()
        _failures.update(write=0, invalid=0)
    _listed["at"] = 0.0
