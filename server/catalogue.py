"""A seller's public catalogue.

Live: gs://$SILAH_PRIVATE_BUCKET/catalogue/<seller_code>.json with a 60-second
cache, falling back to data/sellers/<seller_code>.json. If storage fails or is slow, her page
keeps showing the last good copy (server/held.py). With OFFLINE=1,
private/catalogue/<seller_code>.json (the laptop's live catalogue, written
only by `onboard approve`), then data/sellers/. Sticker 000 always resolves to the stand-in seller S-00
read from fixtures/bundle/sellers/S-00.json, never from data/.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path

from server import cloud, held

log = logging.getLogger("silah.catalogue")
ROOT = Path(__file__).resolve().parent.parent
STANDIN = ROOT / "fixtures" / "bundle" / "sellers" / "S-00.json"
DATA_SELLERS = ROOT / "data" / "sellers"
# On a laptop the live catalogue is PRIVATE/catalogue/ (gitignored); SILAH_PRIVATE_DIR moves it (screenshots).
PRIVATE = Path(os.environ.get("SILAH_PRIVATE_DIR") or ROOT / "private")
SELLER_CODE = re.compile(r"^S-\d\d\Z")
TTL_SECONDS = 60
MISSING_SECONDS = 5  # "she has no shop yet" is asked again soon: another process may just have published it

_cache: dict[str, tuple[float, dict | None]] = {}
_failed: dict[str, float] = {}  # when the last read of her shop failed or was slow
_epoch: dict[str, int] = {}  # goes up when this process publishes her shop, so an older read cannot undo it
_reads = held.Reads()


def standin_seller() -> dict:
    return json.loads(STANDIN.read_text(encoding="utf-8"))


def _from_data(code: str) -> dict | None:
    path = DATA_SELLERS / f"{code}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _from_private(code: str) -> dict | None:
    """The laptop's live catalogue: written only by onboard approve (docs/CONTRACT.md section 3)."""
    path = PRIVATE / "catalogue" / f"{code}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def read_now(code: str) -> tuple[dict | None, int]:
    """(her live entry, its generation) straight from the bucket, past the cache; (None, 0) if she has none."""
    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not bucket:
        return None, 0
    body, generation = cloud.read(bucket, f"catalogue/{code}.json")
    return (None, 0) if body is None else (json.loads(body), generation)


def _refresh(code: str, epoch: int) -> dict | None:
    try:
        found = read_now(code)[0] or _from_data(code)
    except Exception as exc:
        if _epoch.get(code, 0) == epoch:  # a read from before she published says nothing about her new page
            _failed[code] = time.monotonic()
        log.warning("a shop could not be read (%s); pages keep the last good copy", type(exc).__name__)
        raise
    if _epoch.get(code, 0) == epoch:
        _failed.pop(code, None)
        _cache[code] = (time.monotonic(), found)
    return found


def remember(code: str, entry: dict) -> None:
    """This process has just put her shop online: show it from now on, whatever an older read still brings."""
    _epoch[code] = _epoch.get(code, 0) + 1
    _failed.pop(code, None)
    _cache[code] = (time.monotonic(), entry)


def seller(code: str) -> dict | None:
    """The catalogue for a seller code, or None if there is none (or it cannot be read and was never known)."""
    if not SELLER_CODE.fullmatch(code or ""):
        return None
    if os.environ.get("OFFLINE") == "1":
        return _from_private(code) or _from_data(code)
    now = time.monotonic()
    at, known = _cache.get(code) or (now, None)
    if code in _cache and now - at < (TTL_SECONDS if known else MISSING_SECONDS):
        return known
    if known is not None and not held.usable(at, now):
        known = None
    if known is not None and now - _failed.get(code, -1e9) < held.RETRY_AFTER:
        return known
    epoch = _epoch.get(code, 0)
    read = _reads.start((code, epoch), lambda: _refresh(code, epoch))
    try:
        return read.result(held.PAGE_WAIT if known is not None else held.FIRST_WAIT)
    except Exception:  # noqa: BLE001 - it failed, or it is slow: never "she has no shop" when we know her shop
        _failed[code] = time.monotonic()
        return known if known is not None else _from_data(code)


def media(code: str, name: str) -> bytes | None:
    """One of a live seller's media files: private/media/<code>/ on a laptop, else the private bucket."""
    if os.environ.get("OFFLINE") == "1":
        path = PRIVATE / "media" / code / name
        return path.read_bytes() if path.is_file() else None
    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not bucket:
        return None
    try:
        return cloud.read(bucket, f"media/{code}/{name}")[0]
    except Exception as exc:  # noqa: BLE001 - her page shows without the picture
        log.warning("a media file could not be read (%s)", type(exc).__name__)
        return None
