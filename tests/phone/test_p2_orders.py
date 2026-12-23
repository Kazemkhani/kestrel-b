"""P2: orders for sellers without WhatsApp. "Order" opens a short form; POST /api/orders stores the request
as waiting; the buyer's details live in the private store only, never in a log, and are gone within 30 days."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from server import catalogue, events, order, orders, phone_pages, private_store, ratelimit, shop, visitor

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
    phone.get("/s/091")  # the shop view gives the browser its signed visitor cookie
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


@pytest.mark.parametrize("lang", ["ar", "en", "hi", "ur", "ml", "ru", "zh"])
@pytest.mark.parametrize("field,wrong", [("name", {"name": ""}), ("phone", {"phone": "12"}), ("consent", {"consent": ""})])
def test_a_mistake_is_said_under_its_own_field_in_the_pages_language(phone, lang, field, wrong):
    import re

    publish_call_shop(phone)
    _, r = place_request(phone, quantity=3, lang=lang, **wrong)
    assert r.status_code == 400 and " novalidate " in r.text  # never the browser's own pop-up
    shown = re.findall(r'<p class="err" id="(\w+)-err" data-test="err-\w+">([^<]+)</p>', r.text)
    assert shown == [(field, phone_pages.e(phone_pages.t(lang, "err_" + field)))]
    assert re.findall(r'aria-describedby="(\w+)-err" aria-invalid="true"', r.text) == [field]
    assert 'name="quantity" value="3"' in r.text and 'name="p" value="khalas"' in r.text  # her order is kept


def test_a_refusal_that_belongs_to_no_field_is_said_above_the_form(phone):
    publish_call_shop(phone)
    phone.get("/s/091")
    r = phone.post("/api/orders", data={"sticker": "091", "p": "khalas", "quantity": "99", "name": "A Buyer", "lang": "en",
                                        "phone": "+15550000009", "deliver_to": "ruwais", "consent": "yes"})
    assert r.status_code == 400 and 'data-test="form-error">Choose from 1 to 20.' in r.text
    assert '<option value="ruwais" selected>' in r.text and " checked>" in r.text


def test_an_unknown_product_never_becomes_another_one(phone):
    publish_call_shop(phone)
    _, r = place_request(phone, p="camel")
    assert r.status_code == 400 and "This product is not on the seller" in r.text and "/api/orders" not in r.text


def test_the_form_shows_what_was_chosen_on_the_shop(phone):
    publish_call_shop(phone)
    r = phone.get("/o/091?i=date-syrup:4&lang=en")
    assert '<b>4</b>' in r.text and "80 AED" in r.text and 'name="quantity" value="4"' in r.text
    assert 'type="radio"' not in r.text and 'type="number"' not in r.text  # shown, not chosen again
    # Silah reads her one product for each order, so a list of two is refused, never cut to one in silence
    assert phone.get("/o/091?i=date-syrup:4,khalas:1").status_code == 404


def test_the_form_in_another_language_is_the_same_tap(phone):
    import re

    publish_call_shop(phone)
    first = phone.get("/o/091?i=khalas:2&lang=en").text
    code = re.search(r'name="order_code" value="([^"]+)"', first).group(1)
    href = re.search(r'<a href="([^"]+)" lang="ur"', first).group(1).replace("&amp;", "&")
    assert f'name="order_code" value="{code}"' in phone.get(href).text
    assert len([e for e in events.all_events() if e["type"] == "tap"]) == 1


@pytest.mark.parametrize("lang", ["ar", "en", "hi", "ur", "ml", "ru", "zh"])
def test_no_page_of_a_phone_order_speaks_of_paying_or_says_silah_does_not_deliver(phone, lang):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    connects = phone_pages.e(shop.strings(lang)["connects"])
    for path in (f"/o/091?i=khalas:1&lang={lang}", f"/o/{code}?lang={lang}"):
        text = phone.get(path).text
        assert connects not in text and "form_pay" not in phone_pages._all()[lang]
        assert not any(w in text.lower() for w in ("payment", "you pay", "nothing to pay"))


def form_of(phone, address="/o/091?i=khalas:3"):
    """The form as the buyer's browser would send it."""
    import re

    phone.get("/s/091")
    page = phone.get(address).text
    hidden = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', page))
    return dict(hidden, name="Test Buyer", phone="+1 555 000 0009", deliver_to="liwa", consent="yes")


def sent(phone, form):
    """(the code the order was stored under, how many orders wait for her)."""
    import re

    r = phone.post("/api/orders", data=form, follow_redirects=False)
    assert r.status_code == 303, r.text  # whatever was wrong with the code, the order goes through
    return re.search(r"/o/([^?]+)", r.headers["location"]).group(1), len(orders.waiting_for("S-91"))


def test_a_link_with_a_chosen_code_never_becomes_the_buyers_order(phone):
    """The attack: a stranger sends a link that holds a code he chose, then opens /o/<code> to follow the order."""
    publish_call_shop(phone)
    form = form_of(phone, "/o/091?i=khalas:3&c=S91-ABCDEF")
    assert form["order_code"] != "S91-ABCDEF"
    assert sent(phone, form)[0] == form["order_code"] and orders.get("S91-ABCDEF") is None
    assert len([e for e in events.all_events() if e["type"] == "tap"]) == 1  # and the tap is counted


def test_a_form_with_a_chosen_code_is_one_order_under_a_new_code(phone):
    publish_call_shop(phone)
    form = dict(form_of(phone), order_code="S91-ABCDEF")
    first, again = sent(phone, form), sent(phone, form)
    assert first == again == (first[0], 1) and first[0] != "S91-ABCDEF" and orders.get("S91-ABCDEF") is None


def test_a_code_signed_for_another_visitor_is_refused(phone):
    """The stranger opens the shop himself, gets a genuine code and signature, and sends those to the buyer."""
    publish_call_shop(phone)
    his = form_of(phone)
    link = f"/o/091?i=khalas:3&c={his['order_code']}&s={his['order_sig']}"
    phone.cookies.clear()
    hers = form_of(phone, link)
    assert hers["order_code"] != his["order_code"]
    code, _ = sent(phone, dict(hers, order_code=his["order_code"], order_sig=his["order_sig"]))
    assert code != his["order_code"] and orders.get(his["order_code"]) is None


def test_a_code_signed_for_another_seller_is_refused(phone):
    publish_call_shop(phone)
    form = form_of(phone)
    vid = phone.cookies.get(visitor.COOKIE).split(".")[0]
    for code, sig in (("S92-ABCDEF", visitor.sign_order("S92-ABCDEF", vid, "S-92")),
                      ("S91-ABCDEF", visitor.sign_order("S91-ABCDEF", vid, "S-92"))):
        assert form_of(phone, f"/o/091?i=khalas:3&c={code}&s={sig}")["order_code"] != code
        assert sent(phone, dict(form, order_code=code, order_sig=sig, quantity=str(3 + (code[2] == "1"))))[0] != code
        assert orders.get(code) is None


def test_a_mistake_in_the_form_keeps_the_same_order_code(phone):
    import re

    publish_call_shop(phone)
    form = form_of(phone)
    r = phone.post("/api/orders", data=dict(form, phone="12"))
    assert r.status_code == 400
    assert dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', r.text)).items() >= {
        "order_code": form["order_code"], "order_sig": form["order_sig"]}.items()


def test_a_whatsapp_shop_takes_no_requests(phone):
    publish_call_shop(phone, seller_code="S-92", contact="whatsapp")
    r = phone.post("/api/orders", json={"sticker": "092", "p": "khalas", "quantity": 1, "name": "A",
                                        "phone": "+15550000009", "deliver_to": "liwa", "consent": True})
    assert r.status_code == 404
    assert phone.post("/api/orders", json={"sticker": "000", "p": "khalas-dates"}).status_code == 404


def test_buyer_details_are_deleted_within_30_days(phone, monkeypatch):
    assert orders.KEEP_BUYER_DAYS + 7 < 30  # the bucket keeps a deleted file 7 more days
    publish_call_shop(phone)
    code, _ = place_request(phone)
    assert orders.purge() == 0 and orders.buyer(code) is not None
    later = orders.clock() + timedelta(days=orders.KEEP_BUYER_DAYS, minutes=1)
    assert orders.purge(later) == 1
    assert orders.buyer(code) is None and orders.get(code) is not None


@pytest.mark.parametrize("visit", ["/s/091", "/s/000", "/o/{code}"])
def test_a_visit_deletes_old_buyer_details_without_another_order(phone, monkeypatch, visit):
    """There is no scheduler: until 23 Dec 2026 only another buyer's order deleted anything, though every buyer is
    promised it."""
    publish_call_shop(phone)
    code, _ = place_request(phone)
    path = f"buyers/{code}.json"
    monkeypatch.setattr(orders, "PURGE_WAIT_SECONDS", 10)
    monkeypatch.setattr(orders, "clock", lambda at=orders.clock() + timedelta(days=21): at)
    phone.get(visit.format(code=code))
    assert private_store.get(path) is not None and orders.buyer(code) is not None
    monkeypatch.setattr(orders, "clock", lambda at=orders.clock() + timedelta(days=2): at)
    assert orders.buyer(code) is None  # past its day it is never shown, even before it is deleted
    assert private_store.get(path) is not None
    assert phone.get(visit.format(code=code)).status_code == 200
    assert private_store.get(path) is None and orders.get(code) is not None


def test_a_store_that_fails_or_hangs_never_stops_a_page(phone, monkeypatch):
    import time

    monkeypatch.setattr(orders, "PURGE_WAIT_SECONDS", 0.1)
    monkeypatch.setattr(orders, "purge", lambda *_: (_ for _ in ()).throw(private_store.StoreUnavailable("Forbidden")))
    assert phone.get("/s/000").status_code == 200
    orders._last_purge.clear()
    monkeypatch.setattr(orders, "purge", lambda *_: time.sleep(2))
    start = time.monotonic()
    assert phone.get("/s/000").status_code == 200 and time.monotonic() - start < 1.5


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



# ---------- the second security review: one client cannot fill a seller's queue ----------

def test_no_visitor_cookie_no_request(phone):
    publish_call_shop(phone)
    page = phone.get("/o/091?p=khalas")
    phone.cookies.clear()
    import re

    code = re.search(r'name="order_code" value="([^"]+)"', page.text).group(1)
    r = phone.post("/api/orders", data={"order_code": code, "sticker": "091", "p": "khalas", "quantity": "1",
                                        "name": "A Buyer", "phone": "+15550000009", "deliver_to": "liwa",
                                        "consent": "yes", "lang": "en"})
    assert r.status_code == 400 and orders.get(code) is None and "wait a moment" in r.text


def test_a_fresh_cookie_cannot_send_a_request(phone, monkeypatch):
    publish_call_shop(phone)
    monkeypatch.setattr(visitor, "MIN_AGE_SECONDS", 30)
    code, r = place_request(phone)
    assert r.status_code == 400 and orders.get(code) is None


def test_over_the_per_visitor_limit_a_request_is_refused(phone):
    publish_call_shop(phone)
    sent = [place_request(phone, quantity=1)[1].status_code for _ in range(4)]
    assert sent[:3] == [303, 303, 303] and sent[3] == 400
    assert len(orders.waiting_for("S-91")) == 3


def test_one_visitor_cannot_fill_a_sellers_queue(phone):
    publish_call_shop(phone)
    for _ in range(3):
        assert place_request(phone, quantity=1)[1].status_code == 303
    ratelimit.reset_orders()  # past the minute: the waiting cap still holds
    code, r = place_request(phone, quantity=1)
    assert r.status_code == 400 and "3 orders waiting" in r.text and orders.get(code) is None
    phone.cookies.clear()  # another buyer is not locked out
    code, r = place_request(phone, quantity=1)
    assert r.status_code == 303 and orders.get(code)["status"] == "waiting"


def test_the_call_reads_at_most_ten_requests_each_visitors_newest_first(phone, monkeypatch):
    publish_call_shop(phone)
    monkeypatch.setattr(orders, "MAX_WAITING_PER_VISITOR", 50)
    monkeypatch.setattr(orders, "MAX_WAITING_PER_ORIGIN", 50)
    monkeypatch.setattr(orders, "NEW_VISITOR_HOURLY", 100)
    monkeypatch.setattr(ratelimit._order_minute, "limit", 100)
    monkeypatch.setattr(ratelimit._order_day, "limit", 100)
    flood = [place_request(phone, quantity=1)[0] for _ in range(12)]
    phone.cookies.clear()
    other = place_request(phone, quantity=2)[0]
    picked = [o["order_code"] for o in orders.waiting_for("S-91", limit=orders.READ_MAX)]
    assert len(picked) == 10 and other in picked and flood[-1] in picked and flood[0] not in picked



# ---------- the third review: quota spent only on stored requests; fresh identities cannot fill her queue ----------

def test_invalid_submissions_do_not_spend_the_quota(phone):
    publish_call_shop(phone)
    for _ in range(3):
        assert place_request(phone, quantity=1, phone="12")[1].status_code == 400
    sent = [place_request(phone, quantity=1)[1].status_code for _ in range(3)]
    assert sent == [303, 303, 303]


def test_a_minted_cookie_that_never_opened_her_shop_is_refused(phone):
    import time as _time

    publish_call_shop(phone)
    phone.cookies.set(visitor.COOKIE, visitor.issue(now=_time.time() - 120))
    r = phone.post("/api/orders", json={"sticker": "091", "p": "khalas", "quantity": 1, "name": "A Buyer",
                                        "phone": "+15550000009", "deliver_to": "liwa", "consent": True})
    assert r.status_code == 400 and r.json()["error"] == "wait"


def test_a_shop_view_seconds_ago_is_not_enough(phone, monkeypatch):
    publish_call_shop(phone)
    monkeypatch.setattr(orders, "MIN_VIEW_SECONDS", 30)
    code, r = place_request(phone)
    assert r.status_code == 400 and orders.get(code) is None


def test_a_burst_of_fresh_identities_cannot_fill_her_queue_but_older_buyers_get_through(phone):
    import time as _time
    from datetime import timedelta as _td

    publish_call_shop(phone)
    for _ in range(orders.NEW_VISITOR_HOURLY):
        phone.cookies.clear()
        assert place_request(phone, quantity=1)[1].status_code == 303
    phone.cookies.clear()
    assert place_request(phone, quantity=1)[1].status_code == 400  # one fresh identity too many
    cookie = visitor.issue(now=_time.time() - 3 * 3600)
    events.record("scan", "091", "S-91", visitor=cookie.split(".")[0], now=orders.clock() - _td(hours=2))
    phone.cookies.clear()
    phone.cookies.set(visitor.COOKIE, cookie)
    code, r = place_request(phone, quantity=1)
    assert r.status_code == 303 and orders.get(code)["new_visitor"] is False


def test_new_visitor_cookies_are_limited_per_address(phone, monkeypatch):
    monkeypatch.setattr(ratelimit._mints, "limit", 2)
    got = []
    for _ in range(3):
        phone.cookies.clear()
        got.append(visitor.COOKIE in phone.get("/s/091").headers.get("set-cookie", ""))
    assert got == [True, True, False]


def test_a_burst_from_one_network_does_not_lock_out_fresh_buyers_on_another(phone):
    publish_call_shop(phone)
    phone.headers["x-forwarded-for"] = "203.0.113.5"
    for _ in range(orders.NEW_VISITOR_HOURLY):
        phone.cookies.clear()
        assert place_request(phone, quantity=1)[1].status_code == 303
    phone.cookies.clear()
    assert place_request(phone, quantity=1)[1].status_code == 400  # that network's fresh-identity limit
    phone.headers["x-forwarded-for"] = "198.51.100.7"
    phone.cookies.clear()
    code, r = place_request(phone, quantity=1)
    assert r.status_code == 303 and orders.get(code)["new_visitor"] is True
    assert "198.51.100.7" not in str(orders.get(code))  # the address itself is never stored



def test_ipv6_addresses_inside_one_64_share_a_bucket_and_mapped_ipv4_is_ipv4(phone):
    from types import SimpleNamespace
    from server.app import origin_hash

    def h(a):
        return origin_hash(SimpleNamespace(headers={"x-forwarded-for": a}, client=None))

    assert h("2001:db8:1:2::1") == h("2001:db8:1:2::ffff")
    assert h("2001:db8:1:2::1") != h("2001:db8:1:3::1")
    assert h("::ffff:203.0.113.5") == h("203.0.113.5")
    assert h("203.0.113.5") != h("203.0.113.6")  # IPv4 exact: carrier-shared blocks are not lumped together


def test_a_buyer_over_a_limit_of_her_own_is_not_told_that_the_seller_is_full(phone, monkeypatch):
    """Three orders in a minute, none of them waiting: the fourth used to hear "many orders waiting, try tomorrow"."""
    publish_call_shop(phone)
    monkeypatch.setattr(orders, "MAX_WAITING_PER_VISITOR", 50)
    for _ in range(3):
        assert place_request(phone, quantity=1)[1].status_code == 303
    text = place_request(phone, quantity=1)[1].text
    assert "Please wait a moment, then send again." in text and "many orders" not in text
    ratelimit._order_minute.reset()
    monkeypatch.setattr(ratelimit._order_day, "limit", 3)
    text = place_request(phone, quantity=1)[1].text
    assert "the most orders we take from one person in a day" in text and "many orders" not in text
    ratelimit.reset_orders()
    monkeypatch.setattr(ratelimit._order_seller, "limit", 0)
    assert "This seller has many orders waiting." in place_request(phone, quantity=1)[1].text


def test_an_order_from_a_page_with_an_older_price_or_product_is_shown_again_and_not_stored(phone):
    publish_call_shop(phone)
    seen = order.mark(catalogue.seller("S-91")["products"][0])
    entry = catalogue.seller("S-91")
    for change in ({"price": dict(entry["products"][0]["price"], value=55)}, {"names": {"ar": "دبس"}}):
        product = dict(entry["products"][0], **change)
        catalogue.remember("S-91", dict(entry, products=[product, entry["products"][1]]))
        path = catalogue.PRIVATE / "catalogue" / "S-91.json"
        path.write_text(json.dumps(dict(entry, products=[product, entry["products"][1]]), ensure_ascii=False), encoding="utf-8")
        code, r = place_request(phone, mark=seen)
        assert r.status_code == 400 and orders.get(code) is None and "A price or a product changed" in r.text
        assert f'name="mark" value="{order.mark(product)}"' in r.text  # sent again, it is what the buyer now sees
        back = phone.get(f"/o/091?i=khalas:2&k={seen}&lang=en", follow_redirects=False)
        assert back.status_code == 303 and back.headers["location"] == "/s/091?i=khalas:2&lang=en&new=1"
    assert place_request(phone, mark=order.mark(product))[1].status_code == 303
    assert place_request(phone)[1].status_code == 303  # a form from before this rule carries no mark


def test_the_trip_back_to_a_changed_shop_is_not_a_second_scan_nor_a_tap(phone):
    publish_call_shop(phone)
    n = len(events.all_events())
    phone.get("/o/091?i=khalas:2&k=00000000&lang=en")  # followed to /s/091?...&new=1
    assert len(events.all_events()) == n


@pytest.mark.parametrize("lang", ["ar", "en", "hi", "ur", "ml", "ru", "zh"])
def test_the_first_step_says_sent_and_not_to_whom(phone, lang):
    """The order is with Silah. Nothing has reached the seller until Silah calls her."""
    word = phone_pages.t(lang, "step_sent")
    sellers = {"ar": "بائعة", "en": "seller", "hi": "विक्रेता", "ur": "بیچنے", "ml": "വിൽപ്പന", "ru": "продав", "zh": "卖家"}
    assert sellers[lang] not in word and sellers[lang] not in phone_pages.t(lang, "form_send")
