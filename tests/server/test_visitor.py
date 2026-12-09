"""The visitor id: a random id issued by the server in a cookie, signed with HMAC."""

import pytest
from fastapi.testclient import TestClient

from server import visitor
from server.app import app


@pytest.fixture(autouse=True)
def real_key(monkeypatch):
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")


def test_issued_cookie_verifies_to_its_id():
    value = visitor.issue()
    vid = visitor.verify(value)
    assert vid is not None
    assert value.startswith(vid + ".")
    assert len(vid) == 16


def test_each_issue_is_a_new_id():
    assert len({visitor.verify(visitor.issue()) for _ in range(200)}) == 200


def test_tampered_or_garbage_values_fail():
    vid, ts, sig = visitor.issue().split(".")
    other = "0" * 16
    assert visitor.verify(f"{other}.{ts}.{sig}") is None
    assert visitor.verify(f"{vid}.{int(ts) - 3600}.{sig}") is None
    assert visitor.verify(f"{vid}.{ts}.{'0' * len(sig)}") is None
    for bad in (None, "", "abc", "a.b.c", vid, "." * 5, "x" * 5000):
        assert visitor.verify(bad) is None


def test_a_cookie_signed_with_another_key_fails(monkeypatch):
    monkeypatch.setenv("SILAH_VISITOR_KEY", "first key for a test")
    value = visitor.issue()
    monkeypatch.setenv("SILAH_VISITOR_KEY", "second key for a test")
    assert visitor.verify(value) is None


def test_development_key_is_labelled_and_used_only_without_a_key(monkeypatch):
    monkeypatch.delenv("SILAH_VISITOR_KEY", raising=False)
    assert visitor.using_development_key() is True
    assert "DEVELOPMENT" in visitor.DEVELOPMENT_KEY
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key for a test")
    assert visitor.using_development_key() is False


def test_with_the_development_key_every_cookie_is_unsigned(monkeypatch):
    monkeypatch.delenv("SILAH_VISITOR_KEY", raising=False)
    assert visitor.verify(visitor.issue()) is None


def test_server_refuses_to_start_without_a_key_unless_offline(monkeypatch):
    monkeypatch.delenv("SILAH_VISITOR_KEY", raising=False)
    monkeypatch.delenv("OFFLINE", raising=False)
    with pytest.raises(RuntimeError, match="SILAH_VISITOR_KEY"):
        visitor.check_startup()
    with pytest.raises(RuntimeError, match="SILAH_VISITOR_KEY"):
        with TestClient(app):
            pass


def test_server_starts_offline_without_a_key_or_online_with_one(monkeypatch):
    monkeypatch.delenv("SILAH_VISITOR_KEY", raising=False)
    monkeypatch.setenv("OFFLINE", "1")
    visitor.check_startup()
    monkeypatch.delenv("OFFLINE")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key for a test")
    visitor.check_startup()
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"ok": True}


def test_a_cookie_counts_as_signed_only_once_it_is_30_seconds_old():
    t = 1_800_000_000
    value = visitor.issue(now=t)
    assert visitor.verify(value, now=t) is not None
    assert visitor.verify_aged(value, now=t) is None
    assert visitor.verify_aged(value, now=t + 29) is None
    assert visitor.verify_aged(value, now=t + visitor.MIN_AGE_SECONDS) == visitor.verify(value, now=t)


def test_a_cookie_from_the_future_is_refused():
    t = 1_800_000_000
    assert visitor.verify(visitor.issue(now=t + 3600), now=t) is None
