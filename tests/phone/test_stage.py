"""The hall screen's feed (server/stage.py): the real event order, who may read it, and that it can never cost a call."""

from __future__ import annotations

import re
import time

import pytest

from server import agent_tools, call_token, calls, orders, private_store, stage

from tests.phone.conftest import CALL, HEADERS, LANGS, TEST_NUMBER, StubModels, publish_call_shop, shop_call, tok
from tests.server.test_wall import NUMBERS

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
    assert heard["products"][0] == {"name_quote": "خلاص", "price_quote": "بخمسة وثلاثين درهم",
                                    "said": [["أبيع خلاص الكيلو", False], ["بخمسة وثلاثين درهم", True]]}
    assert "words_ar" not in heard  # the rest of what she said never enters the feed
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
    assert [(p["name_quote"], p["price_quote"]) for p in heard["products"]] == [("خلاص", None), ("دبس التمر", "بعشرين درهم")]
    assert draft["products"][0]["unread"] is True  # so the wall does not say that she said no price
    assert [(p["name_quote"], p["price"]["value"]) for p in draft["products"]] == [("خلاص", None), ("دبس التمر", 20)]
    assert "عسل" not in str([heard["products"], draft]) and "تسعين" not in str([heard, draft])


def test_when_no_shop_can_be_made_the_screen_says_silah_asks_again(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    r = phone.post("/api/agent/tools/create_draft_shop", headers=HEADERS,
                   json=shop_call(products=[{"name_quote": "عسل السدر"}]))
    assert r.status_code == 422
    assert [e["type"] for e in read(phone, token).json()["events"]] == ["heard", "ask_again"]


def test_a_slow_store_is_waited_for_a_moment_and_no_longer(phone, monkeypatch):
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


@pytest.mark.parametrize("name", ["971000000000", "Umm Saeed 5", "", "x" * 31, "five one two three four five six"])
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
        assert p["name_quote"].split()[-1] in str(p["said"]) and (p["price_quote"] is None or [p["price_quote"], True] in p["said"])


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


# ---------- what an attacker found on 23 December 2026 ----------

def open_and_hear(phone, words, products, **over):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    r = phone.post("/api/agent/tools/create_draft_shop", headers=HEADERS, json=shop_call(words_ar=words, products=products, **over))
    return token, r


@pytest.mark.parametrize("form", NUMBERS)
def test_a_number_said_in_any_form_never_reaches_the_feed(phone, form):
    """Read at the feed, so the page's own mask cannot hide a failure here."""
    said = NUMBERS[form]
    words = f"رقمي {said} وأبيع خلاص الكيلو بخمسة وثلاثين درهم"
    token, r = open_and_hear(phone, words, CALL["products"][:1])
    assert r.status_code == 200, r.text
    events = read(phone, token).json()["events"]
    text = str([{k: v for k, v in e.items() if k != "at"} for e in events])  # a time holds digits of its own
    assert [e["type"] for e in events] == ["heard", "draft"] and "بخمسة وثلاثين درهم" in text
    assert "رقمي" not in text and said not in text and said.split()[0].strip("،") not in text


@pytest.mark.parametrize("form", ["in tens", "feminine", "English", "and then"])
@pytest.mark.parametrize("field", ["name_quote", "unit_quote", "price_quote"])
def test_a_number_inside_what_the_agent_points_at_is_hidden(phone, form, field):
    said = NUMBERS[form]
    product = dict(CALL["products"][0], **{field: f"خلاص {said}" if field == "name_quote" else said})
    words = f"أبيع خلاص {said} الكيلو بخمسة وثلاثين درهم"
    token, r = open_and_hear(phone, words, [product])
    assert r.status_code == 200, r.text
    text = str(read(phone, token).json()["events"])
    assert said not in text and " ".join(said.split()[1:]) not in text, text


def test_a_number_in_a_translated_name_or_unit_is_hidden(phone, monkeypatch):
    class Adds(StubModels):
        def translate(self, fields):
            return {lang: {k: f"{v} zero five zero one two three four five" for k, v in fields.items()} for lang in LANGS}

    monkeypatch.setitem(agent_tools.MODELS, "factory", Adds)
    token, r = open_and_hear(phone, CALL["words_ar"], CALL["products"])
    assert r.status_code == 200, r.text
    draft = read(phone, token).json()["events"][-1]["products"][0]
    assert draft["names"]["en"] == "خلاص •••" and draft["unit_label"]["ru"] == "الكيلو •••"


def test_a_number_hidden_in_her_arabic_name_hides_every_translation(phone):
    said = NUMBERS["in tens"]
    token, r = open_and_hear(phone, f"أبيع خلاص {said} بخمسة وثلاثين درهم",
                             [{"name_quote": f"خلاص {said}", "unit_quote": None, "price_quote": None, "slug_en": "khalas"}])
    assert r.status_code == 200, r.text
    names = read(phone, token).json()["events"][-1]["products"][0]["names"]
    assert list(names) == ["ar"] and "•••" in names["ar"]


@pytest.mark.parametrize("field, part", [("name_quote", "names"), ("unit_quote", "unit_label")])
def test_a_long_name_or_unit_is_cut_in_every_language(phone, field, part):
    """The agent may point at a whole sentence (200 characters). Until 23 Dec 2026 `names` and `unit_label` carried it
    to the feed uncut, with its translations."""
    long = "خلاص من مزرعة أبوي الله يرحمه وأنا ساكنة جنب المسجد"
    product = dict(CALL["products"][0], **{field: long})
    token, r = open_and_hear(phone, f"أبيع خلاص الكيلو {long} بخمسة وثلاثين درهم", [product])
    assert r.status_code == 200, r.text
    body = read(phone, token).json()
    sent = body["events"][-1]["products"][0][part]
    assert list(sent) == ["ar"] and sent["ar"].endswith("…"), sent
    for text in (str(body), str(private_store.get("stage/S-91.json"))):
        assert not any(word in text for word in ("ساكنة", "المسجد")), text


def test_a_short_name_keeps_every_translation_but_a_long_translation_is_left_out(phone, monkeypatch):
    class Rambles(StubModels):
        def translate(self, fields):
            out = super().translate(fields)
            out["ru"] = {k: v + " слово" * 20 for k, v in out["ru"].items()}
            return out

    monkeypatch.setitem(agent_tools.MODELS, "factory", Rambles)
    token, r = open_and_hear(phone, CALL["words_ar"], CALL["products"])
    assert r.status_code == 200, r.text
    draft = read(phone, token).json()["events"][-1]["products"][0]
    for part in ("names", "unit_label"):
        assert set(draft[part]) == (set(LANGS) | {"ar"}) - {"ru"}, draft[part]


@pytest.mark.parametrize("before", range(6))
@pytest.mark.parametrize("field, part", [("name_quote", "names"), ("unit_quote", "unit_label")])
def test_a_number_that_crosses_the_cut_never_shows_its_start(phone, field, part, before):
    said = NUMBERS["in tens"]
    long = " ".join(["خلاص", *["طيب"] * before, said])
    token, r = open_and_hear(phone, f"أبيع خلاص الكيلو {long} بخمسة وثلاثين درهم", [dict(CALL["products"][0], **{field: long})])
    assert r.status_code == 200, r.text
    events = read(phone, token).json()["events"]
    text = str([events[0]["products"], events[-1]["products"]])
    assert "صفر" not in text and "خمسين" not in text, text


HER_LIFE = ("السلام عليكم أنا أم سعيد أعيش مع عيالي جنب المسجد وزوجي مات الله يرحمه وأبيع خلاص الكيلو بخمسة وثلاثين "
            "درهم ودبس التمر العلبة بعشرين درهم وولدي مريض")


def test_nothing_of_her_life_enters_the_screens_file_or_its_feed(phone):
    """No punctuation at all: the first version showed the hall everything before her first price."""
    token, r = open_and_hear(phone, HER_LIFE, CALL["products"])
    assert r.status_code == 200, r.text
    for text in (str(read(phone, token).json()), str(private_store.get("stage/S-91.json"))):
        assert not any(word in text for word in ("عيالي", "المسجد", "زوجي", "يرحمه", "ولدي", "مريض")), text
        assert "وأبيع خلاص الكيلو" in text


def test_the_name_she_agreed_to_comes_with_every_answer(phone):
    """A call started by hand leaves no record, so no call_placed: her name must not depend on it."""
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    body = read(phone, token).json()
    assert (body["events"], body["name"], body["name_ar"]) == ([], "Umm Saeed", "أم سعيد")
    phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS)
    body = read(phone, token).json()
    assert [e["type"] for e in body["events"]] == ["heard", "draft"] and body["name_ar"] == "أم سعيد"


def test_a_slow_store_and_a_slow_translator_together_stay_inside_the_time_her_call_has(phone, monkeypatch):
    """The whole tool, timed. The hooks used to wait two seconds each on top of the translation's own limit."""
    monkeypatch.setattr(agent_tools, "TRANSLATE_SECONDS", 0.5)

    class Never(StubModels):
        def translate(self, fields):
            time.sleep(1.5)
            return {}

    monkeypatch.setitem(agent_tools.MODELS, "factory", Never)
    real = private_store.read

    def read_slowly(name):
        if name.startswith("stage/"):
            time.sleep(3)
        return real(name)

    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    monkeypatch.setattr(private_store, "read", read_slowly)
    began = time.monotonic()
    assert phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS).status_code == 200
    took = time.monotonic() - began
    monkeypatch.setattr(private_store, "read", real)
    stage._keeper.submit(lambda: None).result(timeout=30)
    assert took < 0.5 + stage.HOOK_SECONDS + 1, took


def test_a_new_call_leaves_nothing_of_the_last_one_in_the_feed(phone):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    calls.note_call("S-91")
    phone.post("/api/agent/tools/create_draft_shop", json=shop_call(), headers=HEADERS)
    calls.note_call("S-91")
    events = read(phone, token).json()["events"]  # from the start, as a screen opened now would ask
    assert [e["type"] for e in events] == ["call_placed"] and events[0]["no_face"] is True


def test_an_opening_ends_by_its_own_clock_even_if_its_key_has_not(phone, monkeypatch):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    record = private_store.get("stage/S-91.json")
    private_store.put("stage/S-91.json", dict(record, expires_at=record["opened_exactly"]))
    assert read(phone, token).status_code == 404


def test_a_tools_token_is_refused_for_its_purpose(monkeypatch, phone):
    """Even if a tool's token carried the right opening."""
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    seen = []
    monkeypatch.setattr(call_token, "read", lambda token, purposes: seen.append(purposes) or (_ for _ in ()).throw(call_token.BadToken("x")))
    assert read(phone, "any").status_code == 404 and seen == [("stage",)]


def test_a_store_that_is_down_is_a_clean_503(phone, monkeypatch):
    token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")

    def down(name):
        raise private_store.StoreUnavailable("test")

    monkeypatch.setattr(private_store, "read", down)
    r = read(phone, token)
    assert r.status_code == 503 and r.headers["cache-control"] == "no-store"


def test_her_words_are_never_waited_for_and_no_other_event_for_long(phone, monkeypatch):
    assert stage.HOOK_SECONDS <= 0.5  # it is spent on her call, after the translation's own limit
    monkeypatch.setattr(stage, "HOOK_SECONDS", 5)
    stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
    real = private_store.read
    monkeypatch.setattr(private_store, "read", lambda name: (time.sleep(1.5), real(name))[1])
    began = time.monotonic()
    stage.heard("S-91", CALL["words_ar"], CALL["products"])
    took = time.monotonic() - began
    monkeypatch.setattr(private_store, "read", real)
    stage._keeper.submit(lambda: None).result(timeout=10)
    assert took < 1, took
