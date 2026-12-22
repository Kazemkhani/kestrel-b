"""The spending cap and the cost log (onboard/providers.py), without a paid call: a stub stands in for the client.

Two rules that pull against each other, both kept: a finished translation is never thrown away because a line
could not be written, and no paid call starts unless its cost is already counted."""

from __future__ import annotations

import json
import types

import pytest

from onboard import providers

FIELDS = {"stall_name": "تمور الواحة", "name:0": "خلاص"}


class StubClient:
    """What the model would answer; counts the calls that would have cost money."""

    def __init__(self, before=None, error=None):
        self.calls, self.before, self.error = 0, before, error
        self.models = self

    def generate_content(self, **_):
        self.calls += 1
        if self.before:
            self.before()
        if self.error:
            raise self.error
        usage = types.SimpleNamespace(prompt_token_count=1000, candidates_token_count=2000, thoughts_token_count=0)
        return types.SimpleNamespace(text=json.dumps({"en": {k: "words" for k in FIELDS}}), usage_metadata=usage)


def live(path, client):
    model = providers.Live(providers.CostLog(path))
    model._client = client
    return model


def test_a_paid_call_is_reserved_before_and_settled_after(tmp_path):
    path = tmp_path / "costs" / "log.jsonl"
    seen = []
    client = StubClient(before=lambda: seen.append(providers.CostLog(path).vertex_usd()))
    assert live(path, client).translate(FIELDS)["en"]["name:0"] == "words"
    assert seen == [providers.CALL_RESERVE_USD]  # counted at its most while it runs
    log = providers.CostLog(path)
    assert [e["state"] for e in log.entries()] == ["reserved", "settled"]
    assert log.vertex_usd() == pytest.approx(0.0165)  # then at what it really cost, once


def test_a_failed_cost_line_after_the_call_keeps_the_translation_and_the_count(tmp_path, monkeypatch):
    path = tmp_path / "log.jsonl"
    log = providers.CostLog(path)
    real_add = providers.CostLog.add

    def add(self, entry):
        if entry.get("state") == "settled":
            raise PermissionError("read-only")
        real_add(self, entry)

    monkeypatch.setattr(providers.CostLog, "add", add)
    model = live(path, StubClient())
    assert model.translate(FIELDS)["en"]["stall_name"] == "words"
    assert log.vertex_usd() == providers.CALL_RESERVE_USD  # more than the truth, never less


def test_no_paid_call_when_the_cost_cannot_be_written(tmp_path):
    blocker = tmp_path / "costs"
    blocker.write_text("a file where the folder should be", encoding="utf-8")  # the same failure for every user
    client = StubClient()
    with pytest.raises(providers.SpendNotRecorded):
        live(blocker / "log.jsonl", client).translate(FIELDS)
    assert client.calls == 0


def test_no_paid_call_when_the_log_is_damaged(tmp_path):
    path = tmp_path / "log.jsonl"
    path.write_text('{"provider": "vertex", "estimated_usd": 19.', encoding="utf-8")
    client = StubClient()
    with pytest.raises(providers.SpendNotRecorded):
        live(path, client).translate(FIELDS)
    assert client.calls == 0


def test_the_cap_still_holds(tmp_path):
    path = tmp_path / "log.jsonl"
    providers.CostLog(path).add({"provider": "vertex", "estimated_usd": providers.VERTEX_CAP_USD - 0.2})
    client = StubClient()
    with pytest.raises(providers.SpendCapReached):
        live(path, client).translate(FIELDS)
    assert client.calls == 0


def test_unfinished_calls_count_towards_the_cap(tmp_path):
    """Calls that time out may still have cost money: they stay counted, and the cap is reached."""
    path = tmp_path / "log.jsonl"
    client = StubClient(error=TimeoutError("slow"))
    model = live(path, client)
    most = int(providers.VERTEX_CAP_USD / providers.CALL_RESERVE_USD)
    for _ in range(most):
        with pytest.raises(TimeoutError):
            model.translate(FIELDS)
    with pytest.raises(providers.SpendCapReached):
        model.translate(FIELDS)
    assert client.calls == most


def test_a_call_the_provider_refused_costs_nothing(tmp_path):
    path = tmp_path / "log.jsonl"
    refused = RuntimeError("no permission")
    refused.code = 403
    with pytest.raises(RuntimeError):
        live(path, StubClient(error=refused)).translate(FIELDS)
    assert providers.CostLog(path).vertex_usd() == 0.0


def test_speech_is_reserved_too_and_kept_when_the_second_line_fails(tmp_path, monkeypatch):
    path = tmp_path / "log.jsonl"
    log = providers.CostLog(path)
    real_add = providers.CostLog.add
    monkeypatch.setattr(providers, "_post_eleven", lambda *a, **k: types.SimpleNamespace(content=b"mp3"))
    monkeypatch.setattr(providers.CostLog, "add", lambda self, e: (_ for _ in ()).throw(PermissionError())
                        if e.get("state") == "settled" else real_add(self, e))
    out = providers.speak("مرحبا", "voice", "ar", tmp_path / "a.mp3", log)
    assert out.read_bytes() == b"mp3" and log.eleven_characters() == 5
