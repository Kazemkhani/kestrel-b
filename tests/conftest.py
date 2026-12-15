"""Every test writes events to its own temporary folder, never to var/events/, and starts with empty caches."""

from __future__ import annotations

import pytest

from server import events, live


@pytest.fixture(autouse=True)
def private_event_store(tmp_path, monkeypatch):
    monkeypatch.setenv("SILAH_EVENTS_DIR", str(tmp_path / "events"))
    monkeypatch.delenv("SILAH_EVENTS_BUCKET", raising=False)
    events.reset()
    live.reset()
    yield
    events.reset()
    live.reset()
