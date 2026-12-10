"""Shared helpers for the shipping tests: fake keys, fixtures and a fake sandbox. No network."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from shipping.carriers import ALL

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "shipping" / "fixtures"

# Fake keys: obviously not real, and distinctive so a leak is easy to spot.
FAKE_KEYS = {
    "ARAMEX_USERNAME": "fake-aramex-user-QZX1",
    "ARAMEX_PASSWORD": "fake-aramex-pass-QZX2",
    "ARAMEX_ACCOUNT_NUMBER": "fake-aramex-acct-QZX3",
    "ARAMEX_ACCOUNT_PIN": "fake-aramex-pin-QZX4",
    "ARAMEX_ACCOUNT_ENTITY": "AUH",
    "ARAMEX_ACCOUNT_COUNTRY": "AE",
    "DHL_API_KEY": "fake-dhl-key-QZX5",
    "DHL_API_SECRET": "fake-dhl-secret-QZX6",
    "DHL_ACCOUNT_NUMBER": "fake-dhl-acct-QZX7",
    "FEDEX_CLIENT_ID": "fake-fedex-id-QZX8",
    "FEDEX_CLIENT_SECRET": "fake-fedex-secret-QZX9",
    "FEDEX_ACCOUNT_NUMBER": "fake-fedex-acct-QZXA",
    "UPS_CLIENT_ID": "fake-ups-id-QZXB",
    "UPS_CLIENT_SECRET": "fake-ups-secret-QZXC",
    "UPS_ACCOUNT_NUMBER": "fake-ups-acct-QZXD",
}
SECRET_VALUES = [v for k, v in FAKE_KEYS.items() if "QZX" in v]


def fixture_doc(carrier: str, name: str) -> dict:
    return json.loads((FIXTURES / carrier / f"{name}.json").read_text(encoding="utf-8"))


def sandbox_handler(answers: dict[str, str], seen: list[httpx.Request] | None = None):
    """A MockTransport handler that answers each sandbox host with a fixture.

    answers maps carrier key -> fixture name ("ok" or "not_available").
    Token endpoints answer with a fake token.
    """
    hosts = {c.host: c.key for c in ALL}

    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        key = hosts.get(request.url.host)
        if key is None:
            return httpx.Response(599, json={"error": "unexpected host"})
        if request.url.path.endswith("/oauth/token"):
            return httpx.Response(200, json={"access_token": "fake-token", "expires_in": 3600})
        doc = fixture_doc(key, answers.get(key, "ok"))
        return httpx.Response(doc["http_status"], json=doc["body"])

    return handle
