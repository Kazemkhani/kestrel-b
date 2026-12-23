"""What the server already knows, kept through a brief storage fault, and one storage read at a time per file.

A page never waits long for a newer copy of something it already has: it waits PAGE_WAIT for the read, then goes on
with the last good copy while the read finishes. With no copy at all it waits FIRST_WAIT, because there is nothing
true to show yet. A failed read is never remembered as "there is nothing".
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future

PAGE_WAIT = 1.0  # a good copy is in memory: this long for a newer one
FIRST_WAIT = 8.0  # nothing in memory yet (storage gives up sooner: server/cloud.py)
RETRY_AFTER = 5.0  # after a failed or slow read, pages use the copy they have for this long before trying again
KEEP_SECONDS = 3600.0  # a copy older than this is no longer shown, whatever storage says


class Reads:
    """Runs a read on a thread of its own. Callers who want the same thing at the same time share one read."""

    def __init__(self) -> None:
        self._running: dict[object, Future] = {}
        self._lock = threading.Lock()

    def start(self, key, fn) -> Future:
        with self._lock:
            running = self._running.get(key)
            if running is not None:
                return running
            future = self._running[key] = Future()

        def work() -> None:
            try:
                result, error = fn(), None
            except Exception as exc:  # noqa: BLE001 - handed to whoever waits
                result, error = None, exc
            with self._lock:
                self._running.pop(key, None)
            future.set_exception(error) if error is not None else future.set_result(result)

        threading.Thread(target=work, name="silah-read", daemon=True).start()
        return future


def usable(at: float, now: float | None = None) -> bool:
    return (time.monotonic() if now is None else now) - at < KEEP_SECONDS
