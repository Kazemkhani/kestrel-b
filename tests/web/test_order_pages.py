"""The phone order's form and its order page in a real browser. The pages are drawn by server/phone_pages.py from an
invented order and served in place of the real address, so no order is stored; their styles and scripts are the site's."""

import json
from pathlib import Path

import pytest

from server import catalogue, phone_pages
from tests.web.test_shop_pages import base, browser  # noqa: F401 - the local server and the browser

ROOT = Path(__file__).resolve().parents[2]
CODE = "S00-ABCDEF"


def record(status="waiting", **more):
    product = catalogue.standin_seller()["products"][0]
    return dict({"order_code": CODE, "seller_code": "S-00", "sticker": "001", "product_id": product["product_id"],
                 "product_names": product["names"], "unit_label": product["unit_label"], "price_value": 35.0, "quantity": 3,
                 "quantity_accepted": None, "status": status, "created_at": "2026-12-23T14:02:00+04:00", "answered_at": None,
                 "runner": None, "picked_up_at": None, "handed_over_at": None, "fixture": True}, **more)


def show(browser, base, html, **context):  # noqa: F811
    page = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB", **context).new_page()
    page.problems = []
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.route("**/o/*", lambda r: r.fulfill(body=html[0], content_type="text/html; charset=utf-8"))
    page.goto(f"{base}/o/{CODE}")
    return page


def drawn(rec, lang="en"):
    return phone_pages.render_status(rec, catalogue.standin_seller(), lang)


def test_night_turns_to_day_once_and_a_reload_does_not_play_it_again(browser, base):  # noqa: F811
    html = [drawn(record())]
    page = show(browser, base, html)
    wash = "getComputedStyle(document.querySelector('.wash')).clipPath"
    assert page.evaluate(wash).startswith("circle(0")
    html[0] = drawn(record("accepted", quantity_accepted=3, answered_at="2026-12-23T14:21:00+04:00"))
    page.add_init_script("""document.addEventListener('transitionrun', e => {
        if (e.target.className === 'wash') window.played = (window.played || 0) + 1; })""")
    page.reload()
    page.wait_for_function("window.played === 1")
    page.wait_for_function(wash + ".startsWith('circle(170%')")
    page.reload()
    page.wait_for_timeout(400)
    assert page.evaluate(wash).startswith("circle(170%") and page.evaluate("window.played") is None
    assert page.problems == []


@pytest.mark.parametrize("lang", ["en", "ar", "ml", "ur"])
def test_her_yes_is_the_largest_thing_on_the_page(browser, base, lang):  # noqa: F811
    page = show(browser, base, [drawn(record("accepted", quantity_accepted=3), lang)], reduced_motion="reduce")
    sizes = page.evaluate("""() => [...document.querySelectorAll('main *')].filter(e => e.children.length === 0 && e.textContent.trim())
        .map(e => [parseFloat(getComputedStyle(e).fontSize), e.textContent.trim()]).sort((a, b) => b[0] - a[0])""")
    assert sizes[0][1] == "نعم" and sizes[0][0] > 3 * sizes[1][0]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth") and page.problems == []


def test_without_javascript_the_day_still_shows(browser, base):  # noqa: F811
    page = show(browser, base, [drawn(record("accepted", quantity_accepted=3))], java_script_enabled=False)
    assert page.locator("[data-test=big]").is_visible() and page.locator(".ost.is-yes").count() == 1


def test_the_form_says_each_mistake_under_its_field_and_sends_nothing_until_it_is_right(browser, base):  # noqa: F811
    seller = catalogue.standin_seller()
    page = show(browser, base, [phone_pages.render_form(seller, "001", seller["products"][0], 2, CODE, "ar")])
    sent = []
    page.route("**/api/orders", lambda r: (sent.append(r.request.post_data), r.fulfill(body="ok", content_type="text/html")))
    words = json.loads((ROOT / "web" / "shop" / "i18n" / "phone.json").read_text(encoding="utf-8"))["ar"]
    page.locator("[data-test=send-request]").click()
    for field in ("name", "phone", "consent"):
        assert page.locator(f"[data-test=err-{field}]").inner_text() == words["err_" + field]
        box, under = page.locator(f"#{field}").bounding_box(), page.locator(f"[data-test=err-{field}]").bounding_box()
        assert 0 <= under["y"] - (box["y"] + box["height"]) < 90
    assert page.evaluate("document.activeElement.id") == "name" and sent == []
    page.fill("#name", "سارة")
    page.fill("#phone", "+١٥٥٥٠٠٠٠٠٠٩")  # Arabic digits are digits, as the server reads them
    page.check("#consent")
    page.locator("[data-test=send-request]").click()
    page.wait_for_url("**/api/orders")
    assert len(sent) == 1 and "quantity=2" in sent[0] and page.problems == []
