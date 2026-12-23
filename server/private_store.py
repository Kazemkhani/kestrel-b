"""The private store: small JSON records that must never enter the repository or a log.

Holds the phone line's drafts (drafts/<seller>.json), orders (orders/<code>.json), buyers' contact details
(buyers/<code>.json, deleted after 30 days, server/orders.py), the call log (calls/<seller>.json) and one call shown
on the hall screen (stage/<seller>.json, three hours, server/stage.py).

Where: gs://$SILAH_PRIVATE_BUCKET/<name> online (the same private bucket as the registry and the live
catalogue, docs/CONTRACT.md sections 3 and 6); with OFFLINE=1, or with SILAH_PRIVATE_DIR set (tests), a
folder on disk: SILAH_PRIVATE_DIR, else private/ (gitignored). Online with no bucket is a setup fault:
StoreUnavailable, so a page apologises instead of losing a buyer's request.

Never logs a value. Names are checked against a fixed shape, so a caller cannot reach another file.
"""

from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path

from server import catalogue

NAME = re.compile(r"^(drafts|orders|buyers|calls|stage)/[A-Za-z0-9-]{3,40}\.json$")


class StoreUnavailable(Exception):
    """The private store could not be read or written."""


def local_root() -> Path:
    return Path(os.environ.get("SILAH_PRIVATE_DIR") or catalogue.PRIVATE)


def _bucket():
    if os.environ.get("OFFLINE") == "1" or os.environ.get("SILAH_PRIVATE_DIR"):
        return None
    name = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not name:
        raise StoreUnavailable("SILAH_PRIVATE_BUCKET is not set")
    from google.cloud import storage  # imported only when the cloud is used

    return storage.Client().bucket(name)


def _check(name: str) -> str:
    if not NAME.match(name):
        raise ValueError("not a private store name")
    return name


def get(name: str) -> dict | None:
    name = _check(name)
    try:
        bucket = _bucket()
        if bucket is None:
            path = local_root() / name
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
        blob = bucket.blob(name)
        return json.loads(blob.download_as_text()) if blob.exists() else None
    except StoreUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 - never a guess, never the value in a message
        raise StoreUnavailable(type(exc).__name__) from None


def put(name: str, record: dict) -> None:
    name = _check(name)
    body = json.dumps(record, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    try:
        bucket = _bucket()
        if bucket is None:
            path = local_root() / name
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(path)
            return
        bucket.blob(name).upload_from_string(body, content_type="application/json")
    except StoreUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        raise StoreUnavailable(type(exc).__name__) from None


def delete(name: str) -> None:
    name = _check(name)
    try:
        bucket = _bucket()
        if bucket is None:
            (local_root() / name).unlink(missing_ok=True)
            return
        blob = bucket.blob(name)
        if blob.exists():
            blob.delete()
    except StoreUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        raise StoreUnavailable(type(exc).__name__) from None


def names(prefix: str) -> list[str]:
    """Every record name under one of the five folders, sorted."""
    if prefix not in ("drafts", "orders", "buyers", "calls", "stage"):
        raise ValueError("not a private store folder")
    try:
        bucket = _bucket()
        if bucket is None:
            base = local_root() / prefix
            return sorted(f"{prefix}/{p.name}" for p in base.glob("*.json")) if base.is_dir() else []
        return sorted(b.name for b in bucket.client.list_blobs(bucket, prefix=prefix + "/") if NAME.match(b.name))
    except StoreUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001
        raise StoreUnavailable(type(exc).__name__) from None
