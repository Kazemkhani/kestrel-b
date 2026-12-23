"""The hall screen's feed (server/stage.py): the real event order, who may read it, and that it can never cost a call."""

from __future__ import annotations

import re
import time

import pytest

from server import call_token, calls, orders, private_store, stage

from tests.phone.conftest import CALL, HEADERS, TEST_NUMBER, publish_call_shop, shop_call, tok

WORDS = CALL["words_ar"] + " رقمي +971 000 004 567"


def read(client, token, after=0):
    return client.get(f"/api/stage?after={after}", headers={"X-Silah-Stage": token})


def test_one_call_reaches_the_screen_in_order(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    assert read(phone, token).json()["events"] == []
    calls.note_call("S-91")
    first = read(phone, token).json()["events"]
    assert [e["type"] for e in first] == ["call_placed"] and first[0]["name"] == "Umm Saeed"
    publish_call_shop(phone, words_ar=WORDS)
    body = read(phone, token, after=first[0]["seq"]).json()
    assert [e["type"] for e in body["events"]] == ["heard", "draft", "published"]
    heard, draft, published = body["events"]
    assert heard["products"][0] == {"name_quote": "خلاص", "price_quote": "بخمسة وثلاثين درهم"}
    assert [p["price"]["value"] for p in draft["products"]] == [35, 20] and len(draft["products"][0]["names"]) == 7
    assert len(published["languages"]) == 7 and published["shop_pages"] == ["/s/091"] and body["qr"].startswith("<svg")
    assert read(phone, token, after=published["seq"]).json()["events"] == []


def test_no_phone_number_ever_leaves(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    calls.note_call("S-91")
    publish_call_shop(phone, words_ar=WORDS)
    events = str(read(phone, token).json()["events"])
    assert "004 567" not in events and TEST_NUMBER not in events and "S-91" not in events
    assert not re.search(r"\d[\d\s-]{6,}\d", re.sub(r"'(at|seq)': [^,}]+", "", events))


def test_only_a_stage_token_reads_it_and_it_opens_nothing_else(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    for bad in ("", "x", tok("S-91", "shop"), tok("S-91", "orders"), call_token.mint("S-92", "stage", opening="a" * 32),
                call_token.mint("S-91", "stage", opening="a" * 32)):
        assert read(phone, bad).status_code == 404
    r = phone.post("/api/agent/tools/create_draft_shop", json=shop_call(call_token=token), headers=HEADERS)
    assert r.status_code == 403
    r = read(phone, token)
    assert r.headers["cache-control"] == "no-store" and "noindex" in r.headers["x-robots-tag"]


def test_closed_or_expired_is_not_found_and_her_words_are_deleted(phone, monkeypatch):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    stage.main(["close", "--seller", "S-91"])
    assert read(phone, token).status_code == 404
    monkeypatch.setattr(stage, "HOURS", 0)
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    orders.purge()
    assert private_store.names("stage") == []


def test_a_key_ends_with_its_own_opening(phone):
    """Until 23 Dec 2026 a key belonged to the seller: closed and opened again, the old one worked for three hours."""
    old = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    stage.main(["close", "--seller", "S-91"])
    new = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    assert read(phone, old).status_code == 404 and read(phone, new).status_code == 200
    newest = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")  # opened again without a close
    assert read(phone, new).status_code == 404 and read(phone, newest).status_code == 200
    kept = str(private_store.get("stage/S-91.json"))
    assert not any(part in kept for token in (old, new, newest) for part in token.split(".")[3:])  # only a hash is kept


@pytest.mark.parametrize("opened_again", [False, True])
def test_a_close_between_an_events_read_and_its_write_leaves_nothing(phone, monkeypatch, opened_again):
    """`close` runs in another process, so no lock here can hold it off."""
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    real = private_store.write

    def write(name, record, version):
        monkeypatch.setattr(private_store, "write", real)
        stage.main(["close", "--seller", "S-91"])
        if opened_again:
            stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
        return real(name, record, version)

    monkeypatch.setattr(private_store, "write", write)
    assert publish_call_shop(phone)["ok"] is True  # and her call never notices
    held = private_store.get("stage/S-91.json")
    assert (held is None) if not opened_again else not any(e["type"] == "heard" for e in held["events"])


def test_an_event_from_before_this_opening_is_dropped(phone):
    before = stage._now().isoformat()
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    stage._keep("S-91", "heard", before, lambda: {"words_ar": "x", "products": []})
    assert private_store.get("stage/S-91.json")["events"] == []


def test_the_same_publish_sent_twice_is_one_event(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    body = shop_call()
    sha = phone.post("/api/agent/tools/create_draft_shop", json=body, headers=HEADERS).json()["read_back_sha256"]
    for _ in range(2):
        assert phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json={
            "call_token": body["call_token"], "read_back_sha256": sha, "seller_said_yes": True}).status_code == 200
    assert [e["type"] for e in read(phone, token).json()["events"]] == ["heard", "draft", "published"]


def test_it_opens_only_with_her_agreement(phone, capsys):
    assert stage.main(["open", "--seller", "S-91"]) == 1
    assert private_store.names("stage") == []


def test_with_no_stage_open_nothing_is_kept(phone):
    publish_call_shop(phone)
    assert private_store.names("stage") == []


def test_a_broken_screen_never_breaks_her_call(phone, monkeypatch):
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    real = private_store.write

    def write(name, record, version):
        if name.startswith("stage/"):
            raise private_store.StoreUnavailable("test")
        return real(name, record, version)

    monkeypatch.setattr(private_store, "write", write)
    assert publish_call_shop(phone)["ok"] is True


def test_a_second_try_starts_the_screen_again(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    calls.note_call("S-91")
    phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS)
    last = read(phone, token).json()["events"][-1]["seq"]
    calls.note_call("S-91")
    again = read(phone, token, after=last).json()["events"]
    assert [e["type"] for e in again] == ["call_placed"]


def test_a_word_she_did_not_say_never_reaches_the_wall(phone):
    """The agent's pointers are shown as hers only if they stand in her words; the draft says which price is whose."""
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    r = phone.post("/api/agent/tools/create_draft_shop", headers=HEADERS, json=shop_call(products=[
        {"name_quote": "خلاص", "unit_quote": "الكيلو", "price_quote": "بتسعة وتسعين درهم", "slug_en": "khalas"},
        {"name_quote": "عسل السدر", "unit_quote": None, "price_quote": None, "slug_en": "honey"},
        CALL["products"][1]]))
    assert r.status_code == 200, r.text
    heard, draft = read(phone, token).json()["events"]
    assert heard["products"] == [{"name_quote": "خلاص", "price_quote": None},
                                 {"name_quote": "دبس التمر", "price_quote": "بعشرين درهم"}]
    assert [(p["name_quote"], p["price"]["value"]) for p in draft["products"]] == [("خلاص", None), ("دبس التمر", 20)]
    assert "عسل" not in str([heard["products"], draft]) and "تسعين" not in str([heard, draft])


def test_when_no_shop_can_be_made_the_screen_says_silah_asks_again(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    r = phone.post("/api/agent/tools/create_draft_shop", headers=HEADERS,
                   json=shop_call(products=[{"name_quote": "عسل السدر"}]))
    assert r.status_code == 422
    assert [e["type"] for e in read(phone, token).json()["events"]] == ["heard", "ask_again"]


def test_a_slow_store_holds_her_call_for_two_seconds_at_most(phone, monkeypatch):
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    monkeypatch.setattr(stage, "HOOK_SECONDS", 0.1)
    real = private_store.write

    def write(name, record, version):
        if name.startswith("stage/"):
            time.sleep(1.5)
        return real(name, record, version)

    monkeypatch.setattr(private_store, "write", write)
    began = time.monotonic()
    stage.note("S-91", "ask_again")
    assert time.monotonic() - began < 1
    stage._keeper.submit(lambda: None).result(timeout=5)  # let the late one finish inside this test


def test_an_open_stage_is_kept_until_its_time(phone):
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    orders.purge()
    assert private_store.names("stage") == ["stage/S-91.json"]


@pytest.mark.parametrize("name", ["971000000000", "Umm Saeed 5", "", "x" * 31])
def test_the_name_on_the_wall_holds_no_digit_and_is_short(phone, name):
    with pytest.raises(ValueError):
        stage.open_stage("S-91", "أم سعيد", name)
    assert private_store.names("stage") == []


def test_a_closed_sellers_stage_answers_nothing(phone, monkeypatch):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    from server import registry

    monkeypatch.setattr(registry, "status_for", lambda code: "closed")
    assert read(phone, token).status_code == 404


def test_the_page_is_private_and_the_rehearsal_is_the_sample_shop(phone):
    r = phone.get("/stage")
    assert r.status_code == 200 and "S-91" not in r.text and TEST_NUMBER not in r.text
    assert r.headers["cache-control"] == "no-store" and "noindex" in r.headers["x-robots-tag"]
    assert r.headers["referrer-policy"] == "no-referrer"
    data = stage.page_data()
    assert [p["price"]["value"] for p in data["prods"]] == [35, 30, 20, None]
    assert data["note"][0] == "Rehearsal. Sample seller, machine voice."
    for p in data["prods"]:
        assert p["name_quote"] in data["words"] and (p["price_quote"] or "") in data["words"]


def test_the_sticker_on_the_wall_holds_her_own_address(monkeypatch):
    import qrcode

    monkeypatch.setenv("SILAH_PUBLIC_URL", "https://example.test/")
    stage.sticker_svg.cache_clear()
    svg = stage.sticker_svg("/s/091")
    stage.sticker_svg.cache_clear()
    drawn = {(int(x), int(y)) for x, y in re.findall(r"M(\d+) (\d+)h1v1h-1z", svg)}
    qr = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data("https://example.test/s/091")
    qr.make(fit=True)
    assert drawn == {(x, y) for y, row in enumerate(qr.get_matrix()) for x, on in enumerate(row) if on}
