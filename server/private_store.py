"""The private store: small JSON records that must never enter the repository or a log.

Holds the phone line's drafts (drafts/<seller>.json), orders (orders/<code>.json), buyers' contact details
(buyers/<code>.json, deleted after 30 days, server/orders.py), the call log (calls/<seller>.json) and one call shown
on the hall screen (stage/<seller>.json, three hours, server/stage.py).

Where: gs://$SILAH_PRIVATE_BUCKET/<name> online (the same private bucket as the registry and the live
catalogue, docs/CONTRACT.md sections 3 and 6); with OFFLINE=1, or with SILAH_PRIVATE_DIR set (tests), a
folder on disk: SILAH_PRIVATE_DIR, else private/ (gitignored). Online with no bucket is a setup fault:
StoreUnavailable, so a page apologises instead of losing a buyer's request.

Two server processes can run at once (every deploy overlaps two), so a change that depends on what was read goes
through update(), or read() and then write() with the version read() gave: it succeeds only if nobody wrote in
between. put() overwrites whatever is there, for a record that never depends on the one before it.

Never logs a value. Names are checked against a fixed shape, so a caller cannot reach another file. A failure is
logged by its type alone.
"""

from __future__ import annotations

import copy
import fcntl
import json
import logging
import os
import random
import re
import secrets
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

from server import catalogue, cloud

log = logging.getLogger("silah.store")
NAME = re.compile(r"^(drafts|orders|buyers|calls|stage)/[A-Za-z0-9-]{3,40}\.json$")


class StoreUnavailable(Exception):
    """The private store could not be read or written."""


def local_root() -> Path:
    return Path(os.environ.get("SILAH_PRIVATE_DIR") or catalogue.PRIVATE)


def _bucket() -> str | None:
    """The bucket's name, or None when the store is a folder on disk."""
    if os.environ.get("OFFLINE") == "1" or os.environ.get("SILAH_PRIVATE_DIR"):
        return None
    name = os.environ.get("SILAH_PRIVATE_BUCKET")
    if not name:
        raise StoreUnavailable("SILAH_PRIVATE_BUCKET is not set")
    return name


def _check(name: str) -> str:
    if not NAME.fullmatch(name) or "\n" in name:
        raise ValueError("not a private store name")
    return name


@contextmanager
def _storage(doing: str):
    """Any storage fault becomes StoreUnavailable, with one line in the log: what was tried and the kind of fault."""
    try:
        yield
    except (StoreUnavailable, cloud.Conflict):
        raise
    except Exception as exc:  # noqa: BLE001 - never a guess, never the value in a message
        log.warning("private store: %s failed (%s)", doing, type(exc).__name__)
        raise StoreUnavailable(type(exc).__name__) from None


@contextmanager
def _folder_lock():
    """On disk, one writer at a time across every process on this machine."""
    root = local_root()
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _version(stat: os.stat_result) -> str:
    return f"{stat.st_mtime_ns}-{stat.st_ino}-{stat.st_size}"


def _on_disk(path: Path) -> str | int:
    return _version(path.stat()) if path.is_file() else 0


def read(name: str) -> tuple[dict | None, str | int]:
    """(the record, its version) or (None, 0). The version is what write() and delete() take."""
    name = _check(name)
    with _storage("read"):
        bucket = _bucket()
        if bucket is not None:
            body, version = cloud.read(bucket, name)
            return (None, 0) if body is None else (json.loads(body), version)
        try:
            with (local_root() / name).open("rb") as f:
                version = _version(os.fstat(f.fileno()))
                return json.loads(f.read()), version
        except FileNotFoundError:
            return None, 0


def get(name: str) -> dict | None:
    return read(name)[0]


def _body(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def write(name: str, record: dict, version: str | int | None) -> None:
    """Store the record only if the file is still the version that was read (0: there was none), else cloud.Conflict."""
    name = _check(name)
    with _storage("write"):
        bucket = _bucket()
        if bucket is not None:
            cloud.write(bucket, name, _body(record), if_generation=version)
            return
        with _folder_lock():
            path = local_root() / name
            if version is not None and _on_disk(path) != version:
                raise cloud.Conflict(name.split("/", 1)[0])
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
            tmp.write_text(_body(record), encoding="utf-8")
            tmp.replace(path)


def put(name: str, record: dict) -> None:
    """Store the record whatever is there. Never after a read it depends on: that is update()."""
    write(name, record, None)


TRIES = 6


def update(name: str, change: Callable[[dict | None], dict | None]) -> dict | None:
    """Change one record so that no other writer's change is lost. change() gets the record (None if there is none) and
    returns what to store, or None to leave it. If someone wrote in between, it is asked again with their version, so
    it must decide from the record it is given and nothing else. Returns the record as stored."""
    for n in range(TRIES):
        record, version = read(name)
        new = change(copy.deepcopy(record))
        if new is None or new == record:
            return record
        try:
            write(name, new, version)
            return new
        except cloud.Conflict:
            time.sleep(random.uniform(0.01, 0.05) * 2**n)
    log.warning("private store: a record kept changing under us")
    raise StoreUnavailable("busy")


def delete(name: str, version: str | int | None = None) -> None:
    """Delete the record; with a version, only if nobody has written since it was read, else cloud.Conflict."""
    name = _check(name)
    with _storage("delete"):
        bucket = _bucket()
        if bucket is not None:
            cloud.delete(bucket, name, if_generation=version)
            return
        with _folder_lock():
            path = local_root() / name
            if version is not None and _on_disk(path) not in (0, version):
                raise cloud.Conflict(name.split("/", 1)[0])
            path.unlink(missing_ok=True)


def listing(prefix: str, start: str = "") -> dict[str, str | int]:
    """Every record name in a folder (that begins with start), with its version, so an unchanged one is read once."""
    _check(f"{prefix}/any.json")
    with _storage("list"):
        bucket = _bucket()
        if bucket is not None:
            found = cloud.listing(bucket, f"{prefix}/{start}")
        else:
            base = local_root() / prefix
            found = {f"{prefix}/{p.name}": _on_disk(p) for p in base.glob(f"{start}*.json")} if base.is_dir() else {}
        return {name: found[name] for name in sorted(found) if NAME.fullmatch(name)}


def names(prefix: str) -> list[str]:
    """Every record name under one of the five folders, sorted."""
    if prefix not in ("drafts", "orders", "buyers", "calls", "stage"):
        raise ValueError("not a private store folder")
    return list(listing(prefix))
