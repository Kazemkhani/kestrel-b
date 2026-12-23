"""WP-13 unit 3 and WP-14: a real sticker's scan, tap and WhatsApp redirect, the events they write, the seller's
private page with her three answers, /api/live, and team devices. The WhatsApp number here is a fictional
test number (555), never a real one."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from fastapi.testclient import TestClient

from contract.check import check_event
from server import catalogue, events, live, order, ratelimit, registry, visitor
from server.app import app

TOKEN = "a" * 32
TEST_NUMBER = "15550000001"
SELLER = {
    "seller_code": "S-02",
    "status": "open",
    "fixture": False,
    "stall_name": {"ar": "نخيل أم سالم", "en": "Umm Salem's Palms"},
    "market": {"name_ar": "سوق ليوا", "name_en": "Liwa market", "town": "liwa"},
    "description": {"ar": "تمر من مزرعتنا", "en": "Dates from our farm"},
    "delivery": {"ar": "أرسل بالبريد", "en": "I send by post"},
    "products": [
        {"product_id": "khalas-1kg", "names": {"ar": "خلاص", "en": "Khalas"}, "unit_label": {"ar": "كيلو", "en": "1 kg"},
         "price": {"value": 40, "unit": "AED", "kind": "measured", "source": "the seller"}},
    ],
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    reg = {
        "stickers": {"014": "S-02", "015": "S-03", "091": "S-91"},
        "sellers": {
            "S-02": {"whatsapp": TEST_NUMBER, "token": TOKEN, "status": "open"},
            "S-03": {"whatsapp": "971000000000", "token": "b" * 32, "status": "open"},
            "S-91": {"whatsapp": TEST_NUMBER, "token": "c" * 32, "status": "open"},
        },
    }
    (tmp_path / "registry.json").write_text(json.dumps(reg), encoding="utf-8")
    cat = tmp_path / "private" / "catalogue"
    cat.mkdir(parents=True)
    for code in ("S-02", "S-03", "S-91"):
        (cat / f"{code}.json").write_text(json.dumps(dict(SELLER, seller_code=code)), encoding="utf-8")
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(tmp_path / "registry.json"))
    monkeypatch.setattr("server.catalogue.PRIVATE", tmp_path / "private")
    registry.clear_cache()
    ratelimit.reset()
    order.clear_recent()
    yield TestClient(app)
    registry.clear_cache()
    ratelimit.reset()


def stored():
    return events.all_events()


def tap(client, sticker="014", product="khalas-1kg", **kw):
    return client.get(f"/o/{sticker}?p={product}", follow_redirects=False, **kw)


def test_a_real_sticker_tap_sends_the_visitor_to_the_sellers_whatsapp_with_the_order_code(client):
    client.get("/s/014")
    r = tap(client)
    assert r.status_code == 302
    link = urlparse(r.headers["location"])
    assert link.netloc == "wa.me" and link.path == f"/{TEST_NUMBER}"
    text = unquote(parse_qs(link.query)["text"][0])
    tap_event = next(e for e in stored() if e["type"] == "tap")
    assert tap_event["order_code"] in text and tap_event["order_code"].startswith("S02-")
    assert "خلاص" in text
    assert r.headers["cache-control"] == "no-store" and r.headers["referrer-policy"] == "no-referrer"


def test_several_products_reach_her_whatsapp_line_by_line_and_her_number_only_there(client):
    second = {"product_id": "honey", "names": {"ar": "عسل"}, "unit_label": {"ar": "قارورة"}, "price": {"value": None}}
    path = catalogue.PRIVATE / "catalogue" / "S-02.json"
    entry = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(dict(entry, products=entry["products"] + [second])), encoding="utf-8")
    client.get("/s/014")
    r = client.get("/o/014?i=khalas-1kg:3,honey:1&lang=ru", follow_redirects=False)
    assert r.status_code == 302 and TEST_NUMBER not in r.text
    link = urlparse(r.headers["location"])
    assert link.path == f"/{TEST_NUMBER}"
    text = unquote(parse_qs(link.query)["text"][0])
    (tapped,) = [e for e in stored() if e["type"] == "tap"]  # one order, one event, with the first product's id
    assert tapped["product_id"] == "khalas-1kg" and check_event(tapped) == []
    assert text.split("\n") == ["السلام عليكم، رأيت منتجاتكم في سوق ليوا.", "أرغب في طلب:", "3 × خلاص، كيلو",
                                "1 × عسل، قارورة (كم السعر؟)", "المجموع: 120 درهم، بدون التوصيل",
                                f"رمز الطلب: {tapped['order_code']}", "(عبر صِلة)"]
    assert TEST_NUMBER not in text and all(TEST_NUMBER not in v for k, v in r.headers.items() if k != "location")


def test_a_wrong_list_on_a_real_sticker_never_opens_whatsapp(client):
    r = client.get("/o/014?i=khalas-1kg:3,camel:1", follow_redirects=False)
    assert r.status_code == 404 and "location" not in r.headers and stored() == []


def test_the_number_never_appears_in_the_shop_page(client):
    assert TEST_NUMBER not in client.get("/s/014").text


def test_scan_and_tap_events_follow_the_contract_and_join_by_visitor(client):
    client.get("/s/014?lang=ar")
    tap(client)
    kinds = [e["type"] for e in stored()]
    assert kinds == ["scan", "lang", "tap"]
    for e in stored():
        assert check_event(e) == [], e
        assert e["fixture"] is False and e["team_device"] is False and e["seller_code"] == "S-02"
    scan, _, tap_event = stored()
    assert scan["visitor"] is not None and scan["visitor"] == tap_event["visitor"]  # the first scan joins its tap


def test_no_language_event_unless_the_visitor_chose_one(client):
    client.get("/s/014")
    assert [e["type"] for e in stored()] == ["scan"]


def test_a_prefetched_shop_page_writes_no_scan(client):
    client.get("/s/014", headers={"Sec-Purpose": "prefetch"})
    assert stored() == []


def test_a_placeholder_number_is_an_apology_never_a_dead_whatsapp_link(client):
    r = tap(client, sticker="015")
    assert r.status_code == 503 and "wa.me" not in r.headers.get("location", "")
    assert [e for e in stored() if e["type"] == "tap"] == []


def test_an_unknown_product_on_a_real_sticker_is_a_404(client):
    assert tap(client, product="camel").status_code == 404


def test_the_stand_in_tap_is_written_as_a_fixture_event(client):
    client.get("/o/000?p=khalas-dates")
    (e,) = [e for e in stored() if e["type"] == "tap"]
    assert e["fixture"] is True and e["sticker"] == "000"


def test_the_seller_page_lists_her_messages_and_her_answer_becomes_a_confirm_event(client):
    client.get("/s/014")
    tap(client)
    code = next(e for e in stored() if e["type"] == "tap")["order_code"]
    page = client.get(f"/seller/{TOKEN}")
    assert page.status_code == 200 and code in page.text
    assert page.headers["cache-control"] == "no-store" and "noindex" in page.headers["x-robots-tag"]
    r = client.post(f"/seller/{TOKEN}/confirm", data={"order_code": code, "confirm": "sold"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/seller/{TOKEN}?saved={code}"
    (confirm,) = [e for e in stored() if e["type"] == "confirm"]
    assert confirm["confirm"] == "sold" and confirm["order_code"] == code and check_event(confirm) == []
    after = client.get(f"/seller/{TOKEN}?saved={code}").text
    assert 'data-status="sold"' in after and 'data-test="saved"' in after


def test_the_seller_page_never_shows_a_visitor_id(client):
    client.get("/s/014")
    tap(client)
    vid = next(e for e in stored() if e["type"] == "tap")["visitor"]
    assert vid and vid not in client.get(f"/seller/{TOKEN}").text


def test_a_seller_can_answer_only_her_own_codes(client):
    tap(client, sticker="091")
    other = next(e for e in stored() if e["type"] == "tap")["order_code"]
    r = client.post(f"/seller/{TOKEN}/confirm", data={"order_code": other, "confirm": "sold"}, follow_redirects=False)
    assert r.status_code == 400
    assert [e for e in stored() if e["type"] == "confirm"] == []


@pytest.mark.parametrize("token", ["x" * 32, "short", "a" * 31 + "!"])
def test_an_unknown_seller_token_is_the_404_notice(client, token):
    assert client.get(f"/seller/{token}").status_code == 404
    assert client.post(f"/seller/{token}/confirm", data={"order_code": "S02-ABCDEF", "confirm": "sold"}).status_code == 404


def test_api_live_counts_real_stickers_apart_from_the_demo_and_the_stand_in(client):
    client.get("/s/014")
    tap(client)
    tap(client, sticker="091")
    client.get("/o/000?p=khalas-dates")
    live.reset()
    body = client.get("/api/live").json()
    assert body["scans"] == 1 and body["taps"] == 1
    assert body["by_seller"] == {"S-02": {"scans": 1, "taps": 1}}
    assert body["demo"]["taps"] == 1
    assert "visitor" not in json.dumps(body) or body.get("visitor") is None
    for e in stored():
        if e["type"] == "tap":
            assert e["order_code"] not in json.dumps(body)


def test_a_marked_team_phone_is_left_out_of_every_count(client, monkeypatch):
    monkeypatch.setenv("PRESENTER_CODE", "a code used only by these tests")
    assert client.post("/team", data={"code": "wrong"}).status_code == 403
    r = client.post("/team", data={"code": "a code used only by these tests"})
    assert r.status_code == 200 and r.cookies.get("silah_team")
    client.get("/s/014")
    tap(client)
    assert {e["team_device"] for e in stored()} == {True}
    live.reset()
    assert client.get("/api/live").json()["taps"] == 0
    code = next(e for e in stored() if e["type"] == "tap")["order_code"]
    assert code not in client.get(f"/seller/{TOKEN}").text


def test_an_event_that_cannot_be_written_never_breaks_the_page(client, monkeypatch):
    def broken(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(events.Path, "write_text", broken)
    assert client.get("/s/014").status_code == 200
    assert tap(client).status_code == 302
    assert events.write_failures()["write"] >= 2


def test_a_tap_over_the_limit_still_opens_whatsapp_but_writes_no_event(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "count_tap", lambda *a: False)
    r = tap(client)
    assert r.status_code == 302 and "wa.me" in r.headers["location"]
    assert [e for e in stored() if e["type"] == "tap"] == []


def test_the_servers_own_event_check_agrees_with_the_contract_checker():
    good = events.make("tap", "014", "S-02", product_id="khalas-1kg", order_code="S02-7K3QMA", visitor="ab" * 8)
    assert events.valid(good) and check_event(good) == []
    bad = [
        dict(good, type="buy"), dict(good, sticker="14"), dict(good, order_code=None), dict(good, lang="fr"),
        dict(good, seller_code="S2"), dict(good, ts="2026-12-15 10:00"), dict(good, team_device="no"),
        dict(good, type="confirm", confirm=None), {**good, "ip": "x"},
    ]
    for b in bad:
        assert not events.valid(b) and check_event(b) != [], b


def test_the_real_funnel_counts_only_confirmed_enquiries_and_sold_orders(client):
    from funnel import live as funnel_live

    client.get("/s/014")
    tap(client)
    tap(client)
    codes = [e["order_code"] for e in stored() if e["type"] == "tap"]
    client.post(f"/seller/{TOKEN}/confirm", data={"order_code": codes[0], "confirm": "received"})
    client.post(f"/seller/{TOKEN}/confirm", data={"order_code": codes[1], "confirm": "sold"})
    client.get("/o/000?p=khalas-dates")
    tap(client, sticker="091")
    funnel = funnel_live.build(stored(), {"S-02": 1})
    total = funnel["total"]
    assert total["unique_scans"]["value"] == 1 and total["order_taps"]["value"] == 2
    assert total["enquiries_confirmed"]["value"] == 2 and total["orders_confirmed"]["value"] == 1
    assert total["order_taps"]["kind"] == "measured"
    assert funnel["left_out"]["stand_in_events"] == 1 and funnel["left_out"]["hall_demo_events"] == 1
    text = json.dumps(funnel)
    assert all(code not in text for code in codes)
    assert all(e["visitor"] not in text for e in stored() if e["visitor"])
