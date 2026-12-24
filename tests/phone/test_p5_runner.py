"""P5 and P4: a Silah Runner carries an accepted order. After her yes on the call (and her yes to a
runner), the order appears on runner R-00's page; "Picked up" and "Handed over" show on the buyer's page."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from server import orders

from tests.phone.conftest import HEADERS, RUNNER_TOKEN, SELLER_TOKEN, place_request, publish_call_shop, tok

ROOT = Path(__file__).resolve().parents[2]
SET = "/api/agent/tools/set_order_status"


def accepted_with_runner(phone, runner=True):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    phone.post(SET, headers=HEADERS, json={"call_token": tok("S-91", "orders"), "speaking_with_seller": True, "order_code": code, "status": "accepted",
                                          "she_said_yes": True, "runner_wanted": runner, "pickup_note": "after Asr"})
    return code


def test_an_unknown_runner_token_is_a_404(phone):
    assert phone.get("/r/" + "x" * 32).status_code == 404
    assert phone.post("/r/" + "x" * 32 + "/step", data={"order_code": "S91-2345AB", "step": "picked_up"}).status_code == 404


def test_a_waiting_order_is_not_on_the_runner_page(phone):
    publish_call_shop(phone)
    code, _ = place_request(phone)
    page = phone.get(f"/r/{RUNNER_TOKEN}?lang=en")
    assert page.status_code == 200 and code not in page.text and "No pickups right now" in page.text
    assert page.headers["x-robots-tag"].startswith("noindex")


def test_the_accepted_order_appears_on_r00s_page_with_where_and_when(phone):
    code = accepted_with_runner(phone)
    assert orders.get(code)["runner"] == "R-00"
    page = phone.get(f"/r/{RUNNER_TOKEN}?lang=en").text
    assert code in page and "Liwa market" in page and "after Asr" in page and "Hand over in" in page
    assert 'href="tel:+15550000009"' in page  # the runner may call the buyer at the handover
    assert "A Silah Runner collects it and calls you." in phone.get(f"/o/{code}?lang=en").text


def test_no_runner_unless_she_asked(phone):
    code = accepted_with_runner(phone, runner=False)
    assert orders.get(code)["runner"] is None
    assert code not in phone.get(f"/r/{RUNNER_TOKEN}").text
    assert orders.to_contact() == [code]  # so the team knows whom to contact: she never gets his number
    assert "The Silah team will contact you about delivery." in phone.get(f"/o/{code}?lang=en").text


def test_she_never_receives_the_buyers_number_and_nobody_says_she_does(phone):
    code = accepted_with_runner(phone, runner=False)
    page = phone.get(f"/seller/{SELLER_TOKEN}").text
    assert code in page and "5550000009" not in page and "Test Buyer" not in page
    assert "Silah keeps the buyer&#x27;s name and number" in page or "Silah keeps the buyer's name and number" in page
    assert "We never see the visitor" not in page
    words = json.loads((ROOT / "web" / "shop" / "i18n" / "phone.json").read_text(encoding="utf-8"))
    assert "to the seller" not in words["en"]["form_consent"] and "within 30 days" in words["en"]["form_consent"]
    team = {"en": "team", "ar": "فريق", "hi": "टीम", "ur": "ٹیم", "ml": "ടീ", "ru": "оманда", "zh": "团队"}
    for lang, word in team.items():  # every language says who makes contact, on the form and after her yes
        assert word in words[lang]["st_contact"] and word in words[lang]["form_consent"], lang


def test_picked_up_then_handed_over_show_on_the_buyers_page(phone):
    code = accepted_with_runner(phone)
    r = phone.post(f"/r/{RUNNER_TOKEN}/step", data={"order_code": code, "step": "picked_up", "lang": "en"},
                   follow_redirects=False)
    assert r.status_code == 303
    buyer = phone.get(f"/o/{code}?lang=en").text
    assert "Your order is on its way." in buyer and 'data-test="step-picked-up" data-state="done"' in buyer
    phone.post(f"/r/{RUNNER_TOKEN}/step", data={"order_code": code, "step": "handed_over"})
    buyer = phone.get(f"/o/{code}?lang=en").text
    assert "Handed over. Enjoy it." in buyer and 'data-test="step-handed-over" data-state="done"' in buyer
    assert 'http-equiv="refresh"' not in buyer
    runner = phone.get(f"/r/{RUNNER_TOKEN}?lang=en").text
    assert "Handed over so far: 1" in runner and code not in runner.split('data-test="runner-count"')[0]
    assert orders.buyer(code) is not None  # kept until its day, then purged


def test_handed_over_needs_picked_up_first(phone):
    code = accepted_with_runner(phone)
    r = phone.post(f"/r/{RUNNER_TOKEN}/step", data={"order_code": code, "step": "handed_over"})
    assert r.status_code == 400 and orders.get(code)["handed_over_at"] is None


def test_a_runner_cannot_touch_another_runners_order_or_change_its_status(phone):
    code = accepted_with_runner(phone)
    r = phone.post(f"/r/{RUNNER_TOKEN}/step", data={"order_code": code, "step": "accepted"})
    assert r.status_code == 400
    record = orders.get(code)
    record["runner"] = "R-01"
    from server import private_store

    private_store.put(f"orders/{code}.json", record)
    assert phone.post(f"/r/{RUNNER_TOKEN}/step", data={"order_code": code, "step": "picked_up"}).status_code == 400


def test_the_runner_page_speaks_seven_languages(phone):
    accepted_with_runner(phone)
    for lang in ("ar", "en", "hi", "ur", "ml", "ru", "zh"):
        page = phone.get(f"/r/{RUNNER_TOKEN}?lang={lang}")
        assert page.status_code == 200 and f'lang="{lang}"' in page.text


def test_a_no_is_on_the_teams_list_too_and_leaves_it_once_the_buyer_is_reached(phone):
    """Found in an end-to-end test on 24 December: the agent tells her "we will tell the buyer politely", but only her
    yes reached the team's list, so nobody told the buyer of a no."""
    publish_call_shop(phone)
    code, _ = place_request(phone)
    r = phone.post("/api/agent/tools/set_order_status", headers=HEADERS, json={
        "call_token": tok("S-91", "orders"), "order_code": code, "status": "declined", "speaking_with_seller": True})
    assert r.status_code == 200
    assert orders.to_contact() == [code]
    assert orders.what_to_say(orders.get(code)).startswith("declined")
    orders.mark_contacted(code)
    assert orders.to_contact() == []
    assert orders.get(code)["history"][-1]["step"] == "buyer_contacted"
    with pytest.raises(orders.OrderError):
        orders.mark_contacted(code)  # once only
