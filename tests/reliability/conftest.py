"""The phone line on its ONLINE storage paths: the real Google library against tests/reliability/bucket.py."""

from __future__ import annotations

import threading
import time

import pytest

from server import catalogue, events, live, orders, registry
from tests.phone.conftest import phone  # noqa: F401 - the phone line's own fixture
from tests.reliability.bucket import Bucket

PRIVATE, EVENTS = "t-private", "t-events"
# The two grants read from the live project on 23 Dec 2026 (gcloud storage buckets get-iam-policy).
LIVE_ROLES = {PRIVATE: "objectViewer", EVENTS: "objectCreator"}
NEEDED_ROLES = {PRIVATE: "objectUser", EVENTS: "objectUser"}


def forget() -> None:
    """What a new server process knows: nothing."""
    events.flush(5)
    registry.clear_cache()
    catalogue._cache.clear(), catalogue._failed.clear()
    for code in ("S-91", "S-92"):  # a read still running from the test before must not touch this one
        catalogue._epoch[code] = catalogue._epoch.get(code, 0) + 1
    orders._kept.clear()
    events.reset()
    live.reset()


@pytest.fixture()
def online(phone, monkeypatch, tmp_path):  # noqa: F811
    """phone, but nothing on disk: go(roles) starts the stand-in bucket and returns (client, bucket)."""
    started = []

    def go(roles=NEEDED_ROLES):
        world = Bucket(roles)
        started.append(world)
        world.save(PRIVATE, "registry.json", (tmp_path / "registry.json").read_bytes())
        for name in ("OFFLINE", "SILAH_REGISTRY_PATH", "SILAH_EVENTS_DIR", "SILAH_PRIVATE_DIR"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv("STORAGE_EMULATOR_HOST", world.url)
        monkeypatch.setenv("SILAH_PRIVATE_BUCKET", PRIVATE)
        monkeypatch.setenv("SILAH_EVENTS_BUCKET", EVENTS)
        forget()
        return phone, world

    yield go
    for world in started:
        world.latency, world.slow, world.down = 0.0, {}, False
    forget()
    for world in started:
        world.close()


@pytest.fixture()
def serve():
    """serve(): the app on a real port, with a real event loop and its thread pool. Returns the address."""
    import uvicorn

    from server.app import app

    running = []

    def go() -> str:
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        until = time.monotonic() + 10
        while not server.started and time.monotonic() < until:
            time.sleep(0.02)
        running.append((server, thread))
        return f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"

    yield go
    for server, thread in running:
        server.should_exit = True
        thread.join(10)
