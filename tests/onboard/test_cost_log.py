"""The spending cap and the cost log (onboard/providers.py), without a paid call: a stub stands in for the client.

Two rules that pull against each other, both kept: a finished translation is never thrown away because a line
could not be written, and no paid call starts unless its cost is already counted."""

from __future__ import annotations

import json
import threading
import time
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


@pytest.mark.parametrize("op", ["translate", "speak"])
def test_no_paid_call_when_only_the_first_line_cannot_be_written(tmp_path, monkeypatch, op):
    """The live service on 23 Dec 2026: the log could be read (it was not there yet) and not written."""
    path, client, posted = tmp_path / "log.jsonl", StubClient(), []

    def add(self, entry):
        raise PermissionError("read-only")

    monkeypatch.setattr(providers.CostLog, "add", add)
    monkeypatch.setattr(providers, "_post_eleven", lambda *a, **k: posted.append(a))
    with pytest.raises(providers.SpendNotRecorded):
        if op == "translate":
            live(path, client).translate(FIELDS)
        else:
            providers.speak("مرحبا", "voice", "ar", tmp_path / "a.mp3", providers.CostLog(path))
    assert client.calls == 0 and posted == []


def test_no_paid_call_when_the_log_cannot_be_read(tmp_path, monkeypatch):
    """A log nobody can read hides what was spent: it is never taken for an empty one, even if it can be written."""
    path, client = tmp_path / "log.jsonl", StubClient()
    providers.CostLog(path).add({"provider": "vertex", "estimated_usd": 19.9})
    real = type(path).read_text

    def read_text(self, *a, **k):
        if self == path:
            raise PermissionError("not allowed")
        return real(self, *a, **k)

    monkeypatch.setattr(type(path), "read_text", read_text)
    with pytest.raises(providers.SpendNotRecorded):
        live(path, client).translate(FIELDS)
    assert client.calls == 0


def test_calls_at_the_same_moment_cannot_all_take_the_last_headroom(tmp_path, monkeypatch):
    """USD 1.00 is left and each call holds 0.50: of 12 calls at once exactly 2 may start."""
    path = tmp_path / "log.jsonl"
    providers.CostLog(path).add({"provider": "vertex", "estimated_usd": providers.VERTEX_CAP_USD - 2 * providers.CALL_RESERVE_USD})
    real_check = providers.CostLog.check_vertex

    def slow_check(self):  # widen the gap between the check and the line that follows it
        real_check(self)
        time.sleep(0.02)

    monkeypatch.setattr(providers.CostLog, "check_vertex", slow_check)
    done = threading.Event()  # no call finishes, and settles at its small true cost, before all 12 were decided
    client = StubClient(before=lambda: done.wait(10))
    gate, refused = threading.Barrier(12), []

    def one():
        gate.wait()
        try:
            live(path, client).translate(FIELDS)
        except providers.SpendCapReached:
            refused.append(1)

    threads = [threading.Thread(target=one) for _ in range(12)]
    for t in threads:
        t.start()
    deadline = time.monotonic() + 8
    while client.calls + len(refused) < 12 and time.monotonic() < deadline:
        time.sleep(0.01)
    done.set()
    for t in threads:
        t.join()
    assert (client.calls, len(refused)) == (2, 10)
