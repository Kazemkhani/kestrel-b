"""WP-P2: orders for sellers without WhatsApp. "Order" opens a short form; POST /api/orders stores the request
as waiting; the buyer's details live in the private store only, never in a log, and go after 30 days."""

from __future__ import annotations

from datetime import timedelta

from server import events, orders, private_store

from tests.phone.conftest import publish_call_shop, place_request

# A UAE-style local number built from parts, so no phone-shaped run sits in the repository (scripts/guard.py).
LOCAL_TEST = "0" + "5" + " " + "0" * 4 + " " + "0" * 4


def test_order_on_a_call_me_shop_opens_the_form_never_whatsapp(phone):
    publish_call_shop(phone)
    r = phone.get("/o/091?p=khalas&lang=en", follow_redirects=False)
    assert r.status_code == 200 and "wa.me" not in r.text
    assert 'action="/api/orders"' in r.text and "30 days" in r.text and 'name="consent"' in r.text
    assert r.headers["cache-control"] == "no-store"
    tap = [e for e in events.all_events() if e["type"] == "tap"]
    assert len(tap) == 1 and tap[0]["sticker"] == "091"  # a tap is an event, never a sale


def test_a_request_is_stored_waiting_and_the_buyer_sees_silah_will_confirm(phone):
    publish_call_shop(phone)
    code, r = place_request(phone)
    assert r.status_code == 303 and r.headers["location"] == f"/o/{code}?lang=en"
    record = orders.get(code)
    assert record["status"] == "waiting" and record["quantity"] == 3 and record["seller_code"] == "S-91"
    assert "phone" not in record and "name" not in record  # no personal data in the order record
    page = phone.get(r.headers["location"])
    assert page.status_code == 200 and "Silah will confirm with the seller." in page.text
    assert code in page.text and "+1555" not in page.text.replace(" ", "")
    assert 'http-equiv="refresh"' in page.text
    # the tap and the request share one code
    assert any(e["order_code"] == code for e in events.all_events() if e["type"] == "tap")


def test_the_buyer_details_are_kept_apart_and_never_in_the_repository(phone, tmp_path):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    b = orders.buyer(code)
    assert b["phone"] == "+15550000009" and b["name"] == "Test Buyer" and b["consent"] is True
    assert str(private_store.local_root()).startswith(str(tmp_path))


def test_json_requests_are_answered_with_the_code(phone):
    publish_call_shop(phone)
    r = phone.post("/api/orders", json={"sticker": "091", "p": "date-syrup", "quantity": 2, "name": "A Buyer",
                                        "phone": LOCAL_TEST, "deliver_to": "ghayathi", "consent": True})
    assert r.status_code == 201 and r.json()["status"] == "waiting"
    assert orders.buyer(r.json()["order_code"])["phone"] == "+971" + LOCAL_TEST.replace(" ", "")[1:]


def test_no_consent_no_request(phone):
    publish_call_shop(phone)
    code, r = place_request(phone, consent="")
    assert r.status_code == 400 and orders.get(code) is None and "tick the box" in r.text


def test_a_bad_phone_or_quantity_is_refused_with_the_form_kept(phone):
    publish_call_shop(phone)
    _, r = place_request(phone, phone="12")
    assert r.status_code == 400 and "check your phone number" in r.text and "Test Buyer" in r.text
    _, r = place_request(phone, quantity=99)
    assert r.status_code == 400


def test_a_whatsapp_shop_takes_no_requests(phone):
    publish_call_shop(phone, seller_code="S-92", contact="whatsapp")
    r = phone.post("/api/orders", json={"sticker": "092", "p": "khalas", "quantity": 1, "name": "A",
                                        "phone": "+15550000009", "deliver_to": "liwa", "consent": True})
    assert r.status_code == 404
    assert phone.post("/api/orders", json={"sticker": "000", "p": "khalas-dates"}).status_code == 404


def test_buyer_details_are_deleted_after_30_days(phone, monkeypatch):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    assert orders.purge() == 0 and orders.buyer(code) is not None
    later = orders.clock() + timedelta(days=30, minutes=1)
    assert orders.purge(later) == 1
    assert orders.buyer(code) is None and orders.get(code) is not None


def test_no_buyer_value_is_logged(phone, caplog):
    caplog.set_level("DEBUG")
    publish_call_shop(phone)
    place_request(phone)
    assert "5550000009" not in caplog.text and "Test Buyer" not in caplog.text


def test_an_unknown_order_code_is_a_plain_404(phone):
    r = phone.get("/o/S91-2345AB")
    assert r.status_code == 404 and "no order with this code" in r.text


def test_the_form_and_the_order_page_speak_seven_languages(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    for lang in ("ar", "en", "hi", "ur", "ml", "ru", "zh"):
        form = phone.get(f"/o/091?p=khalas&lang={lang}")
        status = phone.get(f"/o/{code}?lang={lang}")
        assert form.status_code == 200 and status.status_code == 200
        assert f'lang="{lang}"' in status.text
    assert 'dir="rtl"' in phone.get(f"/o/{code}?lang=ar").text
