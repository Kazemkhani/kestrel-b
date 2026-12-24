"""The phone line's tests: a temporary registry and private store, stand-in seller S-00 (and rehearsal seller
S-91 on sticker 091), stand-in runner R-00. Every phone number here is a fictional 555 test number."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server import agent_tools, call_token, catalogue, order, orders, ratelimit, registry, visitor
from server.app import app

from tests import spoken

KEY = "k" * 32
RUNNER_TOKEN = "r" * 32
SELLER_TOKEN = "s" * 32
TEST_NUMBER = "+15550000002"
HEADERS = {"X-Silah-Agent-Key": KEY}
LANGS = ("en", "hi", "ur", "ml", "ru", "zh")

CALL = {
    "seller_code": "S-91",
    "contact": "silah_call",
    "stall_kind": "dates",
    "lang": "ar",
    "words_ar": "اسم الدكان تمور الواحة. أبيع خلاص الكيلو بخمسة وثلاثين درهم، ودبس التمر العلبة بعشرين درهم.",
    "stall_name_quote": "تمور الواحة",
    "products": [
        {"name_quote": "خلاص", "unit_quote": "الكيلو", "price_quote": "بخمسة وثلاثين درهم", "slug_en": "khalas"},
        {"name_quote": "دبس التمر", "unit_quote": "العلبة", "price_quote": "بعشرين درهم", "slug_en": "date-syrup"},
    ],
}


class Phone(TestClient):
    """The voice service. It sends what was said with every answer, so a test that is about something else gets the
    call that fits its answer. The tests about the words themselves (test_read_back.py) send their own."""

    def post(self, url, *, json=None, **rest):
        if str(url).endswith(spoken.SET) and isinstance(json, dict) and "conversation" not in json:
            json = {**json, "conversation": spoken.fits(json)}
        return super().post(url, json=json, **rest)


class StubModels:
    """Translation stub: '<lang>:' before the Arabic, so no number is ever added."""

    text_model = "stub"

    def translate(self, fields):
        return {lang: {k: f"{lang}: {v}" for k, v in fields.items()} for lang in LANGS}


@pytest.fixture()
def phone(tmp_path, monkeypatch):
    reg = {
        "stickers": {"091": "S-91", "092": "S-92"},
        "sellers": {
            "S-91": {"token": SELLER_TOKEN, "status": "open", "runner": "R-00", "phone": TEST_NUMBER,
                     "call_time": "08:00", "market": {"name_ar": "سوق ليوا", "name_en": "Liwa market", "town": "liwa"}},
            "S-92": {"whatsapp": "15550000003", "token": "t" * 32, "status": "open"},
        },
        "runners": {"R-00": {"token": RUNNER_TOKEN, "status": "open"}},
    }
    (tmp_path / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(tmp_path / "registry.json"))
    monkeypatch.setenv("SILAH_AGENT_TOOL_KEY", KEY)
    monkeypatch.setenv("SILAH_CALL_TOKEN_KEY", "c" * 32)
    monkeypatch.delenv("SILAH_PRIVATE_DIR", raising=False)
    monkeypatch.setattr(catalogue, "PRIVATE", tmp_path / "private")
    monkeypatch.setitem(agent_tools.MODELS, "factory", StubModels)
    monkeypatch.setattr(visitor, "MIN_AGE_SECONDS", 0)  # a request needs an aged cookie; tests age it at once
    monkeypatch.setattr(orders, "MIN_VIEW_SECONDS", 0)  # and a shop view 30 s before; tests view at once
    registry.clear_cache()
    ratelimit.reset()
    order.clear_recent()
    orders._last_purge.clear()
    yield Phone(app)
    registry.clear_cache()
    ratelimit.reset()


def tok(seller="S-91", purpose="shop"):
    return call_token.mint(seller, purpose)


def shop_call(**over):
    """The call's body as the agent sends it: the seller only inside the server-signed call token."""
    body = dict(CALL, **over)
    seller = body.pop("seller_code")
    if "call_token" not in body:
        body["call_token"] = tok(seller, "shop")
    return body


def publish_call_shop(client, **over):
    body = shop_call(**over)
    r = client.post("/api/agent/tools/create_draft_shop", json=body, headers=HEADERS)
    assert r.status_code == 200, r.text
    sha = r.json()["read_back_sha256"]
    r2 = client.post("/api/agent/tools/publish_shop", headers=HEADERS,
                     json={"call_token": body["call_token"], "read_back_sha256": sha, "seller_said_yes": True})
    assert r2.status_code == 200, r2.text
    return r2.json()


def place_request(client, sticker="091", product="khalas", quantity=3, **form):
    client.get(f"/s/{sticker}")  # the buyer opens her shop first (a scan with the visitor's id)
    page = client.get(f"/o/{sticker}?p={product}")
    assert page.status_code == 200, page.text
    import re as _re

    code, sig = (_re.search(rf'name="{k}" value="([^"]+)"', page.text).group(1) for k in ("order_code", "order_sig"))
    data = {"order_code": code, "order_sig": sig, "sticker": sticker, "p": product, "quantity": str(quantity), "name": "Test Buyer",
            "phone": "+1 555 000 0009", "deliver_to": "liwa", "consent": "yes", "lang": "en"}
    data.update(form)
    r = client.post("/api/orders", data=data, follow_redirects=False)
    return code, r
