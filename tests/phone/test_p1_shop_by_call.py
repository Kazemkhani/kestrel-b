"""P1: a seller's shop from one Silah call. The tool feeds onboard.pipeline (same checks, same read-back),
and the shop is published only with her yes and the hash of the read-back she heard."""

from __future__ import annotations

import json

from contract.check import check_seller
from server import catalogue, private_store

from tests.phone.conftest import CALL, HEADERS, publish_call_shop, shop_call, tok

URL = "/api/agent/tools/create_draft_shop"


def test_tools_are_off_without_a_key(phone, monkeypatch):
    monkeypatch.delenv("SILAH_AGENT_TOOL_KEY")
    r = phone.post(URL, json=shop_call(), headers=HEADERS)
    assert r.status_code == 503 and r.json()["ok"] is False


def test_a_wrong_key_is_refused(phone):
    r = phone.post(URL, json=shop_call(), headers={"X-Silah-Agent-Key": "x" * 32})
    assert r.status_code == 401
    assert phone.post(URL, json=shop_call()).status_code == 401


def test_the_call_makes_a_draft_read_back_in_arabic_with_every_price_from_her_words(phone):
    r = phone.post(URL, json=shop_call(), headers=HEADERS)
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
    call = shop_call(products=[dict(CALL["products"][0], price_quote="بخمسين درهم")])
    body = phone.post(URL, json=call, headers=HEADERS).json()
    assert body["ok"] and body["ask_price_for"] == ["خلاص"]
    draft = private_store.get("drafts/S-91.json")["draft"]
    assert draft["products"][0]["price"]["value"] is None


def test_a_product_not_in_her_words_is_dropped(phone):
    call = shop_call(products=[{"name_quote": "عسل", "price_quote": "بعشرين درهم"}])
    r = phone.post(URL, json=call, headers=HEADERS)
    assert r.status_code == 422 and r.json()["ok"] is False


def test_her_raw_words_reach_no_public_page_or_file(phone):
    """She says yes to the read-back alone. What else stood in the agent's quotes for a price was never read to her."""
    said = "بخمسة وثلاثين درهم بس لبنت أختي أرخص"
    call = {"words_ar": f"اسم الدكان تمور الواحة. أبيع خلاص الكيلو {said} رقمي 1 5 5 5 0 0 0 0 0 0 9.", "contact": "silah_call",
            "products": [{"name_quote": "خلاص", "unit_quote": "الكيلو", "price_quote": said,
                          "slug_en": "khalas 1 555 000 0009"}]}
    assert publish_call_shop(phone, **call)["ok"]
    entry = catalogue.seller("S-91")
    assert entry["products"][0]["price"]["value"] == 35 and check_seller(entry, "S-91.json") == []
    public = [json.dumps(entry, ensure_ascii=False), (catalogue.PRIVATE / "catalogue" / "S-91.json").read_text(encoding="utf-8")]
    public += [phone.get(path).text for path in ("/s/091?lang=ar", "/s/091?lang=en", f"/o/091?i={entry['products'][0]['product_id']}:1&lang=ar", "/api/live")]
    for text in public:
        assert "أختي" not in text and "بخمسة" not in text and "5 5 5 0" not in text and "15550000009" not in text and "555-000" not in text
    assert "quotes" not in public[0]


def test_an_entry_that_still_holds_raw_words_shows_none_of_them(phone):
    """An entry published before 23 Dec 2026 may still carry them in the bucket."""
    publish_call_shop(phone)
    path = catalogue.PRIVATE / "catalogue" / "S-91.json"
    entry = json.loads(path.read_text(encoding="utf-8"))
    entry["products"][0]["quotes"] = {"name": "خلاص", "unit": None, "price": "بخمسة وثلاثين درهم لبنت أختي 1 555 000 0009"}
    path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    page = phone.get("/s/091?lang=ar").text
    assert "said-tile" in page and "أختي" not in page and "555 000" not in page
    assert any("never in a public entry" in e for e in check_seller(entry, "S-91.json"))


def test_a_phone_number_in_her_words_never_reaches_the_draft(phone):
    call = shop_call(words_ar=CALL["words_ar"] + " رقمي 0 5 0 1 2 3 4 5 6 7")
    phone.post(URL, json=call, headers=HEADERS)
    draft = private_store.get("drafts/S-91.json")["draft"]
    assert "1 2 3 4 5" not in draft["transcript_ar"] and "[رقم محذوف]" in draft["transcript_ar"]


def test_publish_needs_her_yes(phone):
    sha = phone.post(URL, json=shop_call(), headers=HEADERS).json()["read_back_sha256"]
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"call_token": tok(), "read_back_sha256": sha})
    assert r.status_code == 400 and catalogue.seller("S-91") is None


def test_publish_needs_the_hash_of_the_read_back_she_heard(phone):
    phone.post(URL, json=shop_call(), headers=HEADERS)
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"call_token": tok(), "read_back_sha256": "0" * 64, "seller_said_yes": True})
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


def test_no_call_token_no_tool(phone):
    body = shop_call()
    del body["call_token"]
    r = phone.post(URL, json=dict(body, seller_code="S-91"), headers=HEADERS)
    assert r.status_code == 403 and private_store.get("drafts/S-91.json") is None


def test_a_forged_or_expired_token_is_refused(phone, monkeypatch):
    good = tok()
    forged = good[:-4] + ("0000" if not good.endswith("0000") else "1111")
    assert phone.post(URL, json=shop_call(call_token=forged), headers=HEADERS).status_code == 403
    assert phone.post(URL, json=shop_call(call_token="S-91.shop.9999999999." + "0" * 64), headers=HEADERS).status_code == 403
    from server import call_token

    monkeypatch.setattr(call_token, "clock", lambda: 4_000_000_000)
    assert phone.post(URL, json=shop_call(call_token=good), headers=HEADERS).status_code == 403


def test_a_raw_seller_code_is_ignored_the_token_decides(phone):
    """A token for S-92 with seller_code S-91 in the body: the draft is S-92's, never S-91's."""
    r = phone.post(URL, json=dict(shop_call(call_token=tok("S-92")), seller_code="S-91"), headers=HEADERS)
    assert r.status_code == 200 and r.json()["seller"] == "S-92"
    assert private_store.get("drafts/S-91.json") is None


def test_a_token_for_another_seller_cannot_publish_her_shop(phone):
    sha = phone.post(URL, json=shop_call(), headers=HEADERS).json()["read_back_sha256"]
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"call_token": tok("S-92"), "read_back_sha256": sha, "seller_said_yes": True})
    assert r.status_code == 404 and catalogue.seller("S-91") is None


def test_an_orders_token_cannot_build_or_overwrite_a_shop(phone):
    publish_call_shop(phone)
    before = catalogue.seller("S-91")
    r = phone.post(URL, json=shop_call(call_token=tok("S-91", "orders")), headers=HEADERS)
    assert r.status_code == 403
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"call_token": tok("S-91", "orders"), "read_back_sha256": "0" * 64, "seller_said_yes": True})
    assert r.status_code == 403 and catalogue.seller("S-91") == before


def test_unknown_or_closed_sellers_are_refused(phone, tmp_path):
    assert phone.post(URL, json=shop_call(call_token=tok("S-55")), headers=HEADERS).status_code == 403
    import json as _json

    from server import registry

    reg = _json.loads((tmp_path / "registry.json").read_text())
    reg["sellers"]["S-91"]["status"] = "closed"
    (tmp_path / "registry.json").write_text(_json.dumps(reg))
    registry.clear_cache()
    assert phone.post(URL, json=shop_call(), headers=HEADERS).status_code == 403


def test_no_token_key_no_token(phone, monkeypatch):
    good = tok()
    monkeypatch.delenv("SILAH_CALL_TOKEN_KEY")
    assert phone.post(URL, json=shop_call(call_token=good), headers=HEADERS).status_code == 403


def test_no_value_is_logged(phone, caplog):
    caplog.set_level("DEBUG")
    publish_call_shop(phone)
    text = caplog.text
    assert "خلاص" not in text and "5550000002" not in text


def test_the_morning_line_tool_reads_the_stand_in_only(phone):
    r = phone.get(f"/api/agent/tools/get_seller_morning_line?call_token={tok('S-00', 'morning')}&lang=en", headers=HEADERS)
    assert r.status_code == 200 and r.json()["stand_in"] is True and r.json()["say_this"]
    r = phone.get(f"/api/agent/tools/get_seller_morning_line?call_token={tok('S-91', 'morning')}&lang=en", headers=HEADERS)
    assert r.status_code == 404
    assert phone.get("/api/agent/tools/get_seller_morning_line?lang=en", headers=HEADERS).status_code == 403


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


def test_a_product_with_no_english_name_never_takes_its_address_from_its_place(phone):
    """product-1, product-2: made again with the syrup first, an open page for two boxes of khalas ordered syrup."""
    nameless = [dict(p, slug_en=slug) for p, slug in zip(CALL["products"], (None, "product-2"))]
    publish_call_shop(phone, products=nameless)
    first = {p["names"]["ar"]: p["product_id"] for p in catalogue.seller("S-91")["products"]}
    publish_call_shop(phone, products=nameless[::-1])
    again = {p["names"]["ar"]: p["product_id"] for p in catalogue.seller("S-91")["products"]}
    assert first == again and len(set(first.values())) == 2 and not any("product" in i for i in first.values())


def test_the_same_name_in_two_sizes_has_two_addresses(phone):
    words = "أبيع خلاص الكيلو بخمسة وثلاثين درهم، وخلاص العلبة بعشرين درهم."
    two = [{"name_quote": "خلاص", "unit_quote": "الكيلو", "price_quote": "بخمسة وثلاثين درهم"},
           {"name_quote": "خلاص", "unit_quote": "العلبة", "price_quote": "بعشرين درهم"}]
    made = []
    for products in (two, two[::-1]):
        publish_call_shop(phone, words_ar=words, products=products, stall_name_quote=None)
        made.append({p["unit_label"]["ar"]: p["product_id"] for p in catalogue.seller("S-91")["products"]})
    assert made[0] == made[1] and len(set(made[0].values())) == 2
