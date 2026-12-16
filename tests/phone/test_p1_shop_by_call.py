"""WP-P1: a seller's shop from one Silah call. The tool feeds onboard.pipeline (same checks, same read-back),
and the shop is published only with her yes and the hash of the read-back she heard."""

from __future__ import annotations

import json

from contract.check import check_seller
from server import catalogue, private_store

from tests.phone.conftest import CALL, HEADERS, publish_call_shop

URL = "/api/agent/tools/create_draft_shop"


def test_tools_are_off_without_a_key(phone, monkeypatch):
    monkeypatch.delenv("SILAH_AGENT_TOOL_KEY")
    r = phone.post(URL, json=CALL, headers=HEADERS)
    assert r.status_code == 503 and r.json()["ok"] is False


def test_a_wrong_key_is_refused(phone):
    r = phone.post(URL, json=CALL, headers={"X-Silah-Agent-Key": "x" * 32})
    assert r.status_code == 401
    assert phone.post(URL, json=CALL).status_code == 401


def test_the_call_makes_a_draft_read_back_in_arabic_with_every_price_from_her_words(phone):
    r = phone.post(URL, json=CALL, headers=HEADERS)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] and body["products_heard"] == 2 and body["ask_price_for"] == []
    assert "خلاص" in body["read_back"] and "٣٥" in body["read_back"] and "٢٠" in body["read_back"]
    assert "تتصل بك" in body["read_back"]  # how buyers reach her is part of what she approves
    assert len(body["read_back_sha256"]) == 64
    assert set(body["languages"]) == {"ar", "en", "hi", "ur", "ml", "ru", "zh"}
    # nothing is published before her yes
    assert catalogue.seller("S-91") is None
    stored = private_store.get("drafts/S-91.json")
    assert stored["draft"]["order_via"] == "silah_call"


def test_a_price_she_did_not_say_is_never_invented(phone):
    call = dict(CALL, products=[dict(CALL["products"][0], price_quote="بخمسين درهم")])
    body = phone.post(URL, json=call, headers=HEADERS).json()
    assert body["ok"] and body["ask_price_for"] == ["خلاص"]
    draft = private_store.get("drafts/S-91.json")["draft"]
    assert draft["products"][0]["price"]["value"] is None


def test_a_product_not_in_her_words_is_dropped(phone):
    call = dict(CALL, products=[{"name_quote": "عسل", "price_quote": "بعشرين درهم"}])
    r = phone.post(URL, json=call, headers=HEADERS)
    assert r.status_code == 422 and r.json()["ok"] is False


def test_a_phone_number_in_her_words_never_reaches_the_draft(phone):
    call = dict(CALL, words_ar=CALL["words_ar"] + " رقمي 0 5 0 1 2 3 4 5 6 7")
    phone.post(URL, json=call, headers=HEADERS)
    draft = private_store.get("drafts/S-91.json")["draft"]
    assert "1 2 3 4 5" not in draft["transcript_ar"] and "[رقم محذوف]" in draft["transcript_ar"]


def test_publish_needs_her_yes(phone):
    sha = phone.post(URL, json=CALL, headers=HEADERS).json()["read_back_sha256"]
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"seller_code": "S-91", "read_back_sha256": sha})
    assert r.status_code == 400 and catalogue.seller("S-91") is None


def test_publish_needs_the_hash_of_the_read_back_she_heard(phone):
    phone.post(URL, json=CALL, headers=HEADERS)
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"seller_code": "S-91", "read_back_sha256": "0" * 64, "seller_said_yes": True})
    assert r.status_code == 409 and catalogue.seller("S-91") is None


def test_after_her_yes_the_shop_is_live_in_seven_languages_with_order(phone):
    body = publish_call_shop(phone)
    assert body["shop_pages"] == ["/s/091"] and body["order_via"] == "silah_call"
    entry = catalogue.seller("S-91")
    assert entry["order_via"] == "silah_call" and "transcript_ar" not in entry
    assert check_seller(entry, "S-91.json") == []
    assert private_store.get("drafts/S-91.json") is None  # her words are not kept after publishing
    for lang in ("ar", "en", "hi", "ur", "ml", "ru", "zh"):
        page = phone.get(f"/s/091?lang={lang}")
        assert page.status_code == 200 and "خلاص" in page.text
    en = phone.get("/s/091?lang=en").text
    assert ">Order<" in en and "WhatsApp" not in en.split('data-test="order-button"')[1][:80]


def test_a_whatsapp_seller_keeps_order_on_whatsapp(phone):
    publish_call_shop(phone, seller_code="S-92", contact="whatsapp")
    page = phone.get("/s/092?lang=en").text
    assert "Order on WhatsApp" in page


def test_the_stand_in_seller_must_be_marked(phone):
    r = phone.post(URL, json=dict(CALL, seller_code="S-00"), headers=HEADERS)
    assert r.status_code == 400


def test_no_value_is_logged(phone, caplog):
    caplog.set_level("DEBUG")
    publish_call_shop(phone)
    text = caplog.text
    assert "خلاص" not in text and "5550000002" not in text


def test_the_morning_line_tool_reads_the_stand_in_only(phone):
    r = phone.get("/api/agent/tools/get_seller_morning_line?seller=S-00&lang=en", headers=HEADERS)
    assert r.status_code == 200 and r.json()["stand_in"] is True and r.json()["say_this"]
    assert phone.get("/api/agent/tools/get_seller_morning_line?seller=S-91&lang=en", headers=HEADERS).status_code == 404


def test_the_agent_spec_says_it_is_an_ai_and_recorded_in_its_first_sentence():
    from pathlib import Path

    spec = json.loads((Path(__file__).resolve().parents[2] / "m3/elevenlabs/silah-seller-line/agent.json").read_text())
    first = spec["conversation_config"]["agent"]["first_message"]
    sentence = first.split(".")[0].split("؟")[0]
    assert "ذكاء اصطناعي" in sentence and "مسجّلة" in sentence
    assert spec["conversation_config"]["agent"]["language"] == "ar"
    for lang, preset in spec["conversation_config"]["language_presets"].items():
        msg = preset["overrides"]["agent"]["first_message"]
        assert msg, lang
    en = spec["conversation_config"]["language_presets"]["en"]["overrides"]["agent"]["first_message"].split(".")[0]
    assert "AI" in en and "recorded" in en
    tools = {p.name.split(".")[0] for p in (Path(__file__).resolve().parents[2] / "m3/elevenlabs/silah-seller-line/tools").glob("*.json")}
    assert {"create_draft_shop", "publish_shop", "get_seller_orders", "set_order_status"} <= tools
