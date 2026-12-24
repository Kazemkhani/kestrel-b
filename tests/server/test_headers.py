"""Browser safety headers (server/headers.py): found missing on the live site in an end-to-end test on 24 December."""

from fastapi.testclient import TestClient

from server.app import app


def test_every_page_carries_the_safety_headers(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    client = TestClient(app)
    for path in ("/", "/s/000", "/healthz", "/shop/base.css", "/s/999"):
        r = client.get(path)
        assert r.headers["x-content-type-options"] == "nosniff", path
        assert r.headers["x-frame-options"] == "DENY", path
        assert r.headers["content-security-policy"] == "frame-ancestors 'none'", path
        assert "strict-transport-security" not in r.headers, path  # plain http on a laptop


def test_hsts_only_over_https_and_a_pages_own_referrer_policy_stands(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    client = TestClient(app)
    r = client.get("/s/000", headers={"X-Forwarded-Proto": "https"})
    assert r.headers["strict-transport-security"] == "max-age=31536000"
    assert client.get("/seller/" + "x" * 32).headers["referrer-policy"] == "no-referrer"
    assert client.get("/").headers["referrer-policy"] == "strict-origin-when-cross-origin"
