"""What real buyers and a real phone call do: double taps, retries, hang-ups, lost replies."""
from __future__ import annotations

import re
import time
from datetime import timedelta

import pytest

from server import calls, catalogue, events, orders, private_store, ratelimit, registry
from tests.phone.conftest import CALL, HEADERS, place_request, publish_call_shop, shop_call, tok

SET = "/api/agent/tools/set_order_status"


def answer(phone, code, status="accepted", **over):
    body = {"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "she_said_yes": True,
            "order_code": code, "status": status}
    body.update(over)
    return phone.post(SET, headers=HEADERS, json=body)


def form_for(phone, **over):
    phone.get("/s/091")
    page = phone.get("/o/091?p=khalas").text
    code = re.search(r'name="order_code" value="([^"]+)"', page).group(1)
    return {"order_code": code, "order_sig": re.search(r'name="order_sig" value="([^"]*)"', page).group(1), "sticker": "091", "p": "khalas", "quantity": "2", "name": "Test Buyer",
            "phone": "+1 555 000 0009", "deliver_to": "liwa", "consent": "yes", "lang": "en", **over}


def send(phone, form):
    return phone.post("/api/orders", data=form, follow_redirects=False)


def test_a_double_tap_on_send_makes_one_order(phone):
    """Until 23 Dec 2026 the same form sent twice (double tap, weak signal, Back) stored two orders."""
    publish_call_shop(phone)
    form = form_for(phone)
    a, b = send(phone, form), send(phone, form)
    assert a.status_code == 303 and b.headers.get("location") == a.headers["location"]
    assert [o["order_code"] for o in orders.waiting_for("S-91")] == [form["order_code"]]


def test_two_taps_at_the_very_same_moment_make_one_order(phone, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    publish_call_shop(phone)
    form = form_for(phone)
    real = private_store.read
    monkeypatch.setattr(private_store, "read", lambda n: (real(n), time.sleep(0.03))[0])
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: send(phone, form), range(4)))
    assert {r.headers.get("location") for r in got} <= {f"/o/{form['order_code']}?lang=en", None}
    assert len(orders.waiting_for("S-91")) == 1


def test_ten_taps_are_never_refused_and_spend_one_place(phone):
    """The limit is three orders a minute: a fourth tap on the same form is not a fourth order."""
    publish_call_shop(phone)
    form = form_for(phone)
    assert {send(phone, form).status_code for _ in range(10)} == {303}
    assert ratelimit._order_seller.hits("S-91") == 1


def test_a_second_tap_on_the_last_order_the_limit_allows_is_not_refused(phone):
    publish_call_shop(phone)
    for _ in range(ratelimit.ORDER_VISITOR_PER_MINUTE):
        form = form_for(phone)
        first = send(phone, form)
    again = send(phone, form)
    assert (first.status_code, again.status_code) == (303, 303) and again.headers["location"] == first.headers["location"]
    assert send(phone, form_for(phone)).status_code == 400  # a new order is still one too many


def test_going_back_and_changing_the_order_makes_a_second_one_and_only_one(phone):
    """The first order is never silently kept in place of what she asked for the second time."""
    publish_call_shop(phone)
    form = form_for(phone)
    send(phone, form)
    changed = dict(form, quantity="5")
    a, b = send(phone, changed), send(phone, changed)
    assert a.status_code == 303 and a.headers["location"] == b.headers["location"] and form["order_code"] not in a.headers["location"]
    assert sorted(o["quantity"] for o in orders.waiting_for("S-91")) == [2, 5]
    assert send(phone, form).headers["location"] == f"/o/{form['order_code']}?lang=en"


def test_a_corrected_phone_number_is_kept(phone):
    publish_call_shop(phone)
    form = form_for(phone)
    send(phone, form)
    r = send(phone, dict(form, phone="+1 555 000 0007"))
    assert orders.buyer(re.search(r"/o/([^?]+)", r.headers["location"]).group(1))["phone"] == "+15550000007"


def test_a_form_whose_first_try_was_half_saved_can_be_sent_again(phone, monkeypatch):
    """Her details were stored and the order was not: the second try must finish the same order."""
    publish_call_shop(phone)
    form = form_for(phone)
    real = private_store.write

    def fail_on_the_order(name, *a):
        if name.startswith("orders/"):
            raise private_store.StoreUnavailable("ServiceUnavailable")
        return real(name, *a)

    monkeypatch.setattr(private_store, "write", fail_on_the_order)
    assert send(phone, form).status_code == 503
    monkeypatch.setattr(private_store, "write", real)
    assert send(phone, form).headers["location"] == f"/o/{form['order_code']}?lang=en"


def test_json_sent_twice_is_answered_twice_with_one_order(phone):
    publish_call_shop(phone)
    form = dict(form_for(phone), consent=True)
    a, b = phone.post("/api/orders", json=form), phone.post("/api/orders", json=form)
    assert (a.status_code, b.status_code) == (201, 200) and a.json() == b.json()


@pytest.mark.parametrize("status,extra", [("accepted", {}), ("declined", {}), ("changed", {"quantity": 1}),
                                          ("accepted", {"runner_wanted": True})])
def test_the_same_answer_sent_again_is_confirmed_not_refused(phone, status, extra):
    """A webhook retried after a lost reply used to get 409, and the prompt then tells her it did not go through."""
    publish_call_shop(phone)
    code, _ = place_request(phone)
    first = answer(phone, code, status, **extra)
    stored = orders.get(code)
    again = answer(phone, code, status, **extra)
    assert first.status_code == again.status_code == 200, again.text
    assert again.json() == first.json() and orders.get(code) == stored


@pytest.mark.parametrize("first,then,truth", [
    (("accepted", {}), ("declined", {}), "you said yes to 2"),
    (("declined", {}), ("accepted", {}), "you cannot do"),
    (("changed", {"quantity": 1}), ("accepted", {}), "you said yes to 1"),
    (("accepted", {}), ("changed", {"quantity": 1}), "you said yes to 2"),
])
def test_a_different_second_answer_is_refused_and_the_agent_hears_what_stands(phone, first, then, truth):
    publish_call_shop(phone)
    code = form_for(phone)
    send(phone, code)
    code = code["order_code"]
    assert answer(phone, code, first[0], **first[1]).status_code == 200
    r = answer(phone, code, then[0], **then[1])
    assert r.status_code == 409 and r.json()["ok"] is False and r.json()["recorded_status"] == first[0]
    assert truth in r.json()["say_this_en"] and "was not recorded" in r.json()["say_this_en"]
    assert orders.get(code)["status"] == first[0]


def test_the_same_yes_with_a_new_pickup_time_keeps_the_new_time(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    answer(phone, code, runner_wanted=True, pickup_note="after Asr")
    assert answer(phone, code, runner_wanted=True, pickup_note="after Maghrib").status_code == 200
    assert orders.get(code)["pickup_note"] == "after Maghrib"


def test_publish_sent_again_after_a_lost_reply_says_done(phone):
    """The shop was live, but the retry answered 404 "no draft for this seller"."""
    body = shop_call()
    sha = phone.post("/api/agent/tools/create_draft_shop", json=body, headers=HEADERS).json()["read_back_sha256"]
    pub = {"call_token": body["call_token"], "read_back_sha256": sha, "seller_said_yes": True}
    first = phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=pub)
    page = catalogue.seller("S-91")
    again = phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=pub)
    assert first.status_code == again.status_code == 200 and again.json() == first.json()
    assert catalogue.seller("S-91") == page
    wrong = phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=dict(pub, read_back_sha256="0" * 64))
    assert wrong.status_code == 404  # only for the very read-back she said yes to
    no_yes = phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=dict(pub, seller_said_yes=False))
    assert no_yes.status_code == 400


def test_an_old_publish_sent_again_is_not_called_done_once_another_page_replaced_it(phone):
    body = shop_call()
    old = phone.post("/api/agent/tools/create_draft_shop", json=body, headers=HEADERS).json()["read_back_sha256"]
    pub = {"call_token": body["call_token"], "read_back_sha256": old, "seller_said_yes": True}
    assert phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=pub).status_code == 200
    publish_call_shop(phone, products=[CALL["products"][1]])
    assert phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json=pub).status_code == 404
    assert len(catalogue.seller("S-91")["products"]) == 1


def test_a_second_shop_call_keeps_the_photos_the_runner_added(phone, tmp_path):
    """Catches: a seller calls again to change one price and her product photos disappear."""
    import json

    publish_call_shop(phone)
    path = tmp_path / "private" / "catalogue" / "S-91.json"
    entry = json.loads(path.read_text())
    entry["products"][0]["photo"] = "m/S-91/p1.jpg"
    path.write_text(json.dumps(entry))
    catalogue._cache.clear()
    publish_call_shop(phone, words_ar=CALL["words_ar"].replace("بخمسة وثلاثين", "بأربعين"),
                      products=[dict(CALL["products"][0], price_quote="بأربعين درهم"), CALL["products"][1]])
    assert catalogue.seller("S-91")["products"][0]["photo"] == "m/S-91/p1.jpg"


# ---------- the call-back rules ----------

def test_a_single_digit_call_hour_still_calls_her(phone, tmp_path):
    """Catches: "8:00" in the registry silently means never."""
    import json

    reg = json.loads((tmp_path / "registry.json").read_text())
    reg["sellers"]["S-91"]["call_time"] = "8:00"
    (tmp_path / "registry.json").write_text(json.dumps(reg))
    registry.clear_cache()
    publish_call_shop(phone)
    place_request(phone)
    tomorrow = (orders.clock() + timedelta(days=1)).replace(hour=9, minute=0)
    assert [d["reason"] for d in calls.due(tomorrow)] == ["daily"]


# ---------- names, numbers, codes ----------

@pytest.mark.parametrize("typed", [c + "0" + "5" + "0" * 7 + "9" for c in ("+971 ", "971")] + ["5" + "01234567", "05" + "012345"])
def test_a_mistyped_uae_number_is_caught_or_corrected(typed):
    """Catches: the only way to reach the buyer is stored as a number that cannot ring in the UAE."""
    got = orders.clean_phone(typed)
    assert got is None or re.fullmatch(r"\+9715\d{8}", got), got


@pytest.mark.parametrize("typed", ["12345678", "+12345678", "+1 555 000", "+44 12", "+9665012345", "+971 123", "97112"])
def test_a_number_that_cannot_ring_is_refused(typed):
    """Found in an end-to-end test on 24 December: "12345678" was stored as +12345678, the buyer's only contact."""
    assert orders.clean_phone(typed) is None


@pytest.mark.parametrize("typed,stored", [("02 123 4567", "+971" + "21234567"), ("+971 2 123 4567", "+971" + "21234567"),
                                          ("+44 7700 900123", "+447700900123"), ("0092 300 1234567", "+923001234567"),
                                          ("+33 6 12 34 56 78", "+33612345678")])
def test_a_number_with_its_country_is_kept(typed, stored):
    assert orders.clean_phone(typed) == stored


@pytest.mark.parametrize("path", ["/o/S91-2345AB%0A", "/s/abc%0A", "/m/S-91%0A/p1.jpg", "/seller/x%0A"])
def test_a_trailing_newline_is_never_a_500(phone, path):
    from fastapi.testclient import TestClient
    from server.app import app

    assert TestClient(app, raise_server_exceptions=False).get(path).status_code < 500


@pytest.mark.parametrize("n", ["91", "٠٩١", "91 "])
def test_a_sticker_number_typed_by_hand_opens_the_shop(phone, n):
    publish_call_shop(phone)
    assert phone.get(f"/s/{n}").status_code == 200


def test_a_lower_case_order_code_opens_the_order(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    assert phone.get(f"/o/{code.lower()}").status_code == 200


def test_head_requests_answer_like_get(phone):
    """HEAD / was 404, so link checkers and uptime monitors called the site dead. A HEAD is nobody looking: no event."""
    publish_call_shop(phone)
    for path in ("/", "/?lang=ar", "/sellers", "/twin", "/s/000", "/s/091", "/o/000?p=khalas-dates", "/o/091?p=khalas",
                 "/version.json", "/api/live", "/healthz", "/ready", "/shop/brand/brand.css"):
        r = phone.head(path)
        assert r.status_code == 200 and r.content == b"" and phone.get(path).status_code == 200, path
    assert phone.head("/s/999").status_code == 404
    events.reset()
    before = len(events.all_events())
    phone.head("/s/091?lang=en"), phone.head("/o/091?p=khalas"), phone.head("/o/000?p=khalas-dates")
    assert len(events.all_events()) == before


def test_a_head_request_changes_nothing_that_only_a_post_may(phone):
    assert phone.head("/api/orders").status_code in (404, 405)
