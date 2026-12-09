"""The visitor id: a random id issued by the server in a cookie, signed with HMAC."""

from server import visitor


def test_issued_cookie_verifies_to_its_id():
    value = visitor.issue()
    vid = visitor.verify(value)
    assert vid is not None
    assert value.startswith(vid + ".")
    assert len(vid) == 16


def test_each_issue_is_a_new_id():
    assert len({visitor.verify(visitor.issue()) for _ in range(200)}) == 200


def test_tampered_or_garbage_values_fail():
    vid, sig = visitor.issue().split(".")
    other = "0" * 16
    assert visitor.verify(f"{other}.{sig}") is None
    assert visitor.verify(f"{vid}.{'0' * len(sig)}") is None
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
