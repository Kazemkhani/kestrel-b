"""A seller's public catalogue.

Live: gs://$SILAH_PRIVATE_BUCKET/catalogue/<seller_code>.json with a 60-second
cache, falling back to data/sellers/<seller_code>.json. With OFFLINE=1,
private/catalogue/<seller_code>.json (the laptop's live catalogue, written
only by `onboard approve`), then data/sellers/. Sticker 000 always resolves to the stand-in seller S-00
read from fixtures/bundle/sellers/S-00.json, never from data/.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STANDIN = ROOT / "fixtures" / "bundle" / "sellers" / "S-00.json"
DATA_SELLERS = ROOT / "data" / "sellers"
# On a laptop the live catalogue is PRIVATE/catalogue/ (gitignored); SILAH_PRIVATE_DIR moves it (screenshots).
PRIVATE = Path(os.environ.get("SILAH_PRIVATE_DIR") or ROOT / "private")
SELLER_CODE = re.compile(r"^S-\d\d$")
TTL_SECONDS = 60

_cache: dict[str, tuple[float, dict | None]] = {}


def standin_seller() -> dict:
    return json.loads(STANDIN.read_text(encoding="utf-8"))


def _from_data(code: str) -> dict | None:
    path = DATA_SELLERS / f"{code}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _from_private(code: str) -> dict | None:
    """The laptop's live catalogue: written only by onboard approve (docs/CONTRACT.md section 3)."""
    path = PRIVATE / "catalogue" / f"{code}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _from_bucket(code: str) -> dict | None:
    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not bucket:
        return None
    from google.cloud import storage  # imported only when the cloud is used

    blob = storage.Client().bucket(bucket).blob(f"catalogue/{code}.json")
    if not blob.exists():
        return None
    return json.loads(blob.download_as_text())


def seller(code: str) -> dict | None:
    """The catalogue for a seller code, or None if there is none."""
    if not SELLER_CODE.match(code or ""):
        return None
    if os.environ.get("OFFLINE") == "1":
        return _from_private(code) or _from_data(code)
    now = time.monotonic()
    hit = _cache.get(code)
    if hit and now - hit[0] < TTL_SECONDS:
        return hit[1]
    try:
        found = _from_bucket(code)
    except Exception:
        found = None
    if found is None:
        found = _from_data(code)
    _cache[code] = (now, found)
    return found


def media(code: str, name: str) -> bytes | None:
    """One of a live seller's media files: private/media/<code>/ on a laptop, else the private bucket."""
    if os.environ.get("OFFLINE") == "1":
        path = PRIVATE / "media" / code / name
        return path.read_bytes() if path.is_file() else None
    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not bucket:
        return None
    from google.cloud import storage  # imported only when the cloud is used

    blob = storage.Client().bucket(bucket).blob(f"media/{code}/{name}")
    return blob.download_as_bytes() if blob.exists() else None
