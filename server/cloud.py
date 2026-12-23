"""Google Cloud Storage for the server: one shared client, short waits, and writes that cannot lose another write.

- One client for the whole process. Making one costs a sign-in and new connections, so making one per read was slow.
- Every request has a short time limit, and a short brief-fault retry on top, so storage that hangs can never
  outlast Cloud Run's 30 seconds or the agent's tool.
- read() gives a file's generation, the number Google changes on every write. write() with that number succeeds only
  if nobody has written since (Conflict otherwise). Two server processes run at once during every deploy, so a lock
  in memory is not enough. Generation 0 means "only if there is no such file yet".

tests/reliability/ runs this module, with the real Google library, against a stand-in bucket that enforces roles.
"""

from __future__ import annotations

import os
import secrets
import threading

TIMEOUT_SECONDS = 3.0  # one try
RETRY_SECONDS = 3.0  # no new try is started after this
POOL = 64  # connections kept open; Cloud Run sends one instance at most 40 requests at once

_clients: dict[str, object] = {}
_lock = threading.Lock()


class Conflict(Exception):
    """Somebody else wrote this file since it was read. Read it again before deciding anything."""


def _client():
    where = os.environ.get("STORAGE_EMULATOR_HOST") or ""  # set only by the tests
    with _lock:
        if where not in _clients:
            from google.cloud import storage  # imported only when the cloud is used
            from requests.adapters import HTTPAdapter

            client = storage.Client()
            for scheme in ("https://", "http://"):
                client._http.mount(scheme, HTTPAdapter(pool_connections=4, pool_maxsize=POOL))
            _clients[where] = client
        return _clients[where]


def _limits() -> dict:
    from google.cloud.storage.retry import DEFAULT_RETRY

    return {"timeout": TIMEOUT_SECONDS,
            "retry": DEFAULT_RETRY.with_timeout(RETRY_SECONDS).with_delay(initial=0.2, maximum=1.0)}


def read(bucket: str, name: str) -> tuple[bytes | None, int]:
    """(the file, its generation), or (None, 0) if there is no such file. One request."""
    from google.api_core.exceptions import NotFound

    blob = _client().bucket(bucket).blob(name)
    try:
        body = blob.download_as_bytes(**_limits())
    except NotFound:
        return None, 0
    return body, int(blob.generation or 0)


def write(bucket: str, name: str, body: str | bytes, content_type: str = "application/json",
          if_generation: int | None = None) -> None:
    """Write a file. With if_generation, only if it is still the file that was read, else Conflict."""
    from google.api_core.exceptions import PreconditionFailed

    blob = _client().bucket(bucket).blob(name)
    stamp = secrets.token_hex(8)
    blob.metadata = {"write": stamp}
    try:
        blob.upload_from_string(body, content_type=content_type, if_generation_match=if_generation, **_limits())
    except PreconditionFailed:
        # The first try may have been saved and only its reply lost: then the file holds our own stamp.
        now = _client().bucket(bucket).get_blob(name, **_limits())
        if now is None or (now.metadata or {}).get("write") != stamp:
            raise Conflict(name.split("/", 1)[0]) from None


def create(bucket: str, name: str, body: str | bytes) -> None:
    """Write a file whose name nobody else can hold (it is random). Needs only the right to create."""
    from google.api_core.exceptions import PreconditionFailed

    blob = _client().bucket(bucket).blob(name)
    try:
        blob.upload_from_string(body, content_type="application/json", if_generation_match=0, **_limits())
    except PreconditionFailed:
        pass  # our own first try was saved and only its reply was lost


def delete(bucket: str, name: str, if_generation: int | None = None) -> None:
    from google.api_core.exceptions import NotFound, PreconditionFailed

    try:
        _client().bucket(bucket).blob(name).delete(if_generation_match=if_generation, **_limits())
    except NotFound:
        pass
    except PreconditionFailed:
        raise Conflict(name.split("/", 1)[0]) from None


def listing(bucket: str, prefix: str) -> dict[str, int]:
    """Every file name under a prefix, with its generation, so an unchanged file is never read twice."""
    return {b.name: int(b.generation or 0) for b in _client().list_blobs(bucket, prefix=prefix, **_limits())}
