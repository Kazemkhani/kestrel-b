"""The sample shop's order page offers both ways to reach her: her WhatsApp, or a call from Silah. On our own laptop the
call is real (server/demo.py). For everyone else it is shown: no stranger's tap may ring our seller's phone."""

import json
import re

import pytest
from fastapi.testclient import TestClient

from server import call_token, calls, demo, orders, registry
from server.app import app
from tests.phone.conftest import HEADERS, TEST_NUMBER, tok
from tests.spoken import SET, talk

ORDER = "/o/000?p=khalas-dates&lang=en"


@pytest.fixture()
def hall(phone, tmp_path, monkeypatch):
    """The sample seller is in the registry with the phone in our seller's hand, as on the day."""
    reg = registry._registry()
    reg["sellers"]["S-00"] = {"status": "open", "phone": TEST_NUMBER, "token": "z" * 32}
    path = tmp_path / "hall.json"
    path.write_text(json.dumps(reg), encoding="utf-8")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(path))
    registry.clear_cache()
    return phone


@pytest.fixture()
def laptop(hall):
    r = hall.get(f"/demo/{demo.mint()}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/s/000" and "HttpOnly" in r.headers["set-cookie"]
    return hall


def fields(html):
    form = re.search(r'<form method="post" action="/api/orders">.*?</form>', html, re.S)[0]
    return dict(re.findall(r'name="(\w+)" value="([^"]*)"', form))


def tap(client, address=ORDER):
    r = client.post("/api/orders", data=fields(client.get(address).text), follow_redirects=False)
    assert r.status_code == 303, r.text
    return re.search(r"/o/(S00-\w{6})", r.headers["location"])[1]


@pytest.mark.parametrize("lang", ["ar", "en", "hi", "ur", "ml", "ru", "zh"])
def test_anyone_sees_both_ways_and_the_call_is_only_shown(hall, lang):
    html = hall.get(f"/o/000?i=khalas-dates:2,date-syrup:1&lang={lang}").text
    assert 'data-test="open-whatsapp"' in html and 'data-call="show"' in html and "/api/orders" not in html
    link = re.search(r'href="(/twin[^"]*)"', html)[1]
    assert link.endswith("#call") and hall.get(link).status_code == 200


def test_a_strangers_order_for_the_sample_seller_is_refused(hall):
    form = {"sticker": "000", "p": "khalas-dates", "quantity": "1", "lang": "en", "name": "A", "phone": "+15550000009", "consent": "yes", "deliver_to": "liwa"}
    assert hall.post("/api/orders", data=form).status_code == 404 and orders.all_orders("S-00") == []


@pytest.mark.parametrize("key", ["", "x", "9999999999-" + "0" * 64, "٩٩٩٩٩٩٩٩٩٩-" + "0" * 64])
def test_a_made_up_key_opens_nothing(hall, key):
    assert hall.get(f"/demo/{key}", follow_redirects=False).status_code == 404
    hall.cookies.set(demo.COOKIE, "9999999999-" + "0" * 64)
    assert 'data-call="show"' in hall.get(ORDER).text


def test_a_key_runs_out_and_is_no_call_token(hall, monkeypatch):
    key = demo.mint(60)
    hall.cookies.set(demo.COOKIE, key)
    assert 'data-call="real"' in hall.get(ORDER).text
    with pytest.raises(call_token.BadToken):
        call_token.verify(key, call_token.PURPOSES)
    assert demo.ends(call_token.mint("S-00", "orders")) is None
    now = demo.clock()
    monkeypatch.setattr(demo, "clock", lambda: now + 61)
    assert demo.ends(key) is None and 'data-call="show"' in hall.get(ORDER).text


def test_one_tap_on_our_laptop_is_an_order_she_answers_and_the_page_shows_it(laptop):
    code = tap(laptop, "/o/000?i=khalas-dates:2&lang=en")
    assert 'data-stage="waiting"' in laptop.get(f"/o/{code}?lang=en").text
    record = orders.get(code)
    assert (record["seller_code"], record["quantity"], record["price_value"], record["fixture"]) == ("S-00", 2, 35.0, True)
    heard = laptop.get(f"/api/agent/tools/get_seller_orders?lang=ar&call_token={tok('S-00', 'orders')}", headers=HEADERS).json()
    assert heard["count"] == 1 and "٣٥" in heard["orders"][0]["say_this"]
    said = {"call_token": tok("S-00", "orders"), "speaking_with_seller": True, "she_said_yes": True, "order_code": code, "status": "accepted"}
    first = laptop.post(SET, headers=HEADERS, json={**said, "conversation": talk(("agent", "نأكد الطلب؟"), ("user", "إي"))}).json()
    assert first["saved"] is False and orders.get(code)["status"] == "waiting"
    then = laptop.post(SET, headers=HEADERS, json={**said, "conversation": talk(("tool", first), ("agent", first["say_this_ar"]), ("user", "إي، صح."))}).json()
    assert then["saved"] is True and 'data-stage="accepted"' in laptop.get(f"/o/{code}?lang=en").text


def test_a_double_tap_is_one_order_and_a_new_order_replaces_one_nobody_answered(laptop):
    form = fields(laptop.get(ORDER).text)
    first = {laptop.post("/api/orders", data=form, follow_redirects=False).headers["location"] for _ in "ab"}
    assert len(first) == 1 and len(orders.waiting_for("S-00")) == 1
    code = tap(laptop, "/o/000?p=date-syrup&lang=en")
    assert [o["order_code"] for o in orders.waiting_for("S-00")] == [code]
    assert orders.buyer(code)["name"] == demo.BUYER["name"]


def test_an_answered_order_is_never_dropped(laptop):
    code = tap(laptop)
    orders.answer(seller_code="S-00", code=code, status="accepted")
    tap(laptop, "/o/000?p=date-syrup&lang=en")
    assert orders.get(code)["status"] == "accepted"
    with pytest.raises(ValueError):
        orders.drop_waiting("S-91")


def test_back_after_an_answered_order_is_a_new_order_never_the_old_yes(laptop):
    """The rehearsal ends with a yes; on stage the browser's Back is pressed and the same button is tapped (twice, by a nervous hand)."""
    form, seen = fields(laptop.get(ORDER).text), []
    for _ in range(3):
        where = {laptop.post("/api/orders", data=form, follow_redirects=False).headers["location"] for _ in "ab"}
        code = re.search(r"/o/(S00-\w{6})", where.pop())[1]
        assert not where and code not in seen and 'data-stage="waiting"' in laptop.get(f"/o/{code}?lang=en").text
        assert [o["order_code"] for o in orders.waiting_for("S-00")] == [code]
        orders.answer(seller_code="S-00", code=code, status="accepted")
        seen.append(code)
    assert [orders.get(c)["status"] for c in seen] == ["accepted"] * 3


def test_our_laptop_can_order_many_times_in_a_day(laptop):
    assert len({tap(laptop) for _ in range(12)}) == 12


def test_several_products_have_no_real_call_and_a_changed_form_goes_back_to_the_shop(laptop):
    assert "by-call" not in laptop.get("/o/000?i=khalas-dates:2,date-syrup:1&lang=en").text
    form = fields(laptop.get(ORDER).text)
    for wrong in ({"p": "camel"}, {"quantity": "0"}, {"quantity": "21"}, {"mark": "00000000"}):
        r = laptop.post("/api/orders", data={**form, **wrong}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/s/000?lang=en"
    assert orders.all_orders("S-00") == []


def test_with_no_phone_to_ring_our_laptop_shows_the_call_too(phone):
    phone.get(f"/demo/{demo.mint()}", follow_redirects=False)
    assert 'data-call="show"' in phone.get(ORDER).text


def test_the_call_goes_to_the_phone_in_our_sellers_hand(laptop, monkeypatch):
    code, sent = tap(laptop), []
    for name in ("ELEVENLABS_API_KEY", "SILAH_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("SILAH_CALLS_LIVE", "1")
    monkeypatch.setattr(calls, "send", lambda body: sent.append(body) or {"success": True, "conversation_id": "c"})
    ok, message = calls.place("S-00", yes=True)
    assert ok and sent[0]["to_number"] == TEST_NUMBER and TEST_NUMBER not in message
    page = laptop.get(f"/o/{code}?lang=en").text
    assert TEST_NUMBER not in page and re.search(r'data-test="step-call" data-state="done"', page)


def test_the_key_gives_a_strangers_browser_nothing(laptop):
    assert 'data-call="show"' in TestClient(app).get(ORDER).text


def test_after_whatsapp_has_opened_the_call_is_still_offered(laptop):
    html = laptop.get(ORDER).text
    gone = html[html.index("data-gone"):]
    assert 'data-call="real"' in gone and fields(gone) == fields(html)
    assert 'data-call="show"' in TestClient(app).get(ORDER).text.split("data-gone")[1]
