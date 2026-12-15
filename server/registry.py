"""The private registry: sticker to seller code, seller code to number, token and status.

Reads private/registry.json when OFFLINE=1 (or the file named in
SILAH_REGISTRY_PATH, used by tests), else gs://$SILAH_PRIVATE_BUCKET/registry.json,
cached for 60 seconds. Shape: docs/CONTRACT.md section 6. Online with no
SILAH_PRIVATE_BUCKET is a setup fault, not an empty registry: it raises
RegistryUnavailable, so every sticker shows the apology instead of "not in use".

Exposes lookups only. Never logs a value and never returns one to a page:
the number leaves this module only for the wa.me redirect after a tap.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TTL_SECONDS = 60
EMPTY = {"stickers": {}, "sellers": {}}

_cache: dict = {"at": 0.0, "data": None}


class RegistryUnavailable(Exception):
    """The registry could not be read; the caller shows an apology, never a guess."""


def offline() -> bool:
    return os.environ.get("OFFLINE") == "1"


def clear_cache() -> None:
    _cache["at"], _cache["data"] = 0.0, None


def _read_local() -> dict:
    path = Path(os.environ.get("SILAH_REGISTRY_PATH") or ROOT / "private" / "registry.json")
    if not path.is_file():
        return EMPTY
    return json.loads(path.read_text(encoding="utf-8"))


def _read_bucket() -> dict:
    bucket = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not bucket:
        raise RegistryUnavailable("SILAH_PRIVATE_BUCKET is not set")
    from google.cloud import storage  # imported only when the cloud is used

    blob = storage.Client().bucket(bucket).blob("registry.json")
    return json.loads(blob.download_as_text())


def _registry() -> dict:
    now = time.monotonic()
    if _cache["data"] is not None and now - _cache["at"] < TTL_SECONDS:
        return _cache["data"]
    try:
        local = offline() or bool(os.environ.get("SILAH_REGISTRY_PATH"))
        data = _read_local() if local else _read_bucket()
    except Exception as exc:  # any failure: no guess
        raise RegistryUnavailable(type(exc).__name__) from None
    _cache["at"], _cache["data"] = now, data
    return data


def seller_code_for(sticker: str) -> str | None:
    return _registry().get("stickers", {}).get(sticker)


def status_for(seller_code: str) -> str | None:
    seller = _registry().get("sellers", {}).get(seller_code)
    return seller.get("status", "open") if seller else None


def number_for(seller_code: str) -> str | None:
    seller = _registry().get("sellers", {}).get(seller_code)
    return seller.get("whatsapp") if seller else None


def seller_for_token(token: str | None) -> str | None:
    """The seller code whose private page token this is, compared in constant time against every seller."""
    import hmac

    if not token or len(token) != 32 or not token.isalnum():
        return None
    found = None
    for code, entry in sorted(_registry().get("sellers", {}).items()):
        stored = str((entry or {}).get("token") or "")
        if len(stored) == 32 and hmac.compare_digest(stored.encode(), token.encode()) and found is None:
            found = code
    return found
