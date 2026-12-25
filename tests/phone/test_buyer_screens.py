"""A buyer's page that is older than the shop behind it, in a real browser against the real server: the Back button, a
price that changed, a shop made again, a reply that never came. Found by an attacker on 23 December 2026."""

from __future__ import annotations

import re
import threading
import time
import urllib.parse

import pytest
import uvicorn

from server import orders, private_store

from tests.phone.conftest import CALL, place_request, publish_call_shop
from tests.web.test_design import browser, free_port  # noqa: F401 - a fixture

WORDS = CALL["words_ar"]
DEARER = {"words_ar": WORDS.replace("بخمسة وثلاثين درهم", "بخمسة وخمسين درهم"),
          "products": [dict(CALL["products"][0], price_quote="بخمسة وخمسين درهم"), CALL["products"][1]]}
WA = {"seller_code": "S-92", "contact": "whatsapp"}


@pytest.fixture()
def site(phone, browser):  # noqa: F811
    port = free_port()
    server = uvicorn.Server(uvicorn.Config("server.app:app", host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB")
    ctx.base = f"http://127.0.0.1:{port}"
    ctx.sent = []  # every message a WhatsApp redirect carried; WhatsApp itself is never opened

    def tap(route):
        r = route.fetch(max_redirects=0)
        to = r.headers.get("location", "")
        if "wa.me/" in to:
            ctx.sent.append(urllib.parse.unquote(to.split("text=")[1]))
            return route.fulfill(body="<title>WA</title><p id=wa>WhatsApp</p>", content_type="text/html")
        return route.fulfill(response=r)

    ctx.route(re.compile(r".*/o/092\?"), tap)
    yield ctx
    ctx.close()
    server.should_exit = True
    thread.join(timeout=5)


def bar(page):
    page.wait_for_selector(".bar:not([hidden])")
    return page.locator("[data-n]").inner_text(), page.locator("[data-sum]").inner_text()


def plus(page, product, times=1):
    for _ in range(times):
        page.locator(f'[data-id="{product}"] .plus').click()


def language(page, code):
    page.locator(".lang summary").click()
    page.locator(f'.lang a[data-lang="{code}"]').click()
    page.wait_for_url(re.compile(rf"lang={code}"))


def fill(page):
    page.fill("#name", "Test Buyer")
    page.fill("#phone", "+1 555 000 0009")
    page.check("#consent")


def test_back_after_a_change_of_language_keeps_the_list_that_was_ordered(phone, site):
    publish_call_shop(phone, **WA)
    page = site.new_page()
    page.goto(f"{site.base}/s/092?lang=en")
    plus(page, "khalas")
    language(page, "ar")
    plus(page, "khalas", 2)
    plus(page, "date-syrup")
    assert bar(page) == ("4", "125 درهم")
    for _ in range(2):  # order, Back, order again: the same list both times
        page.locator("[data-test=order-button]").click()
        page.wait_for_selector("#wa")
        page.go_back()
        assert bar(page) == ("4", "125 درهم")
    assert len(site.sent) == 2 and all("3 × خلاص" in m and "المجموع: 125 درهم" in m for m in site.sent)
    page.reload()
    assert bar(page) == ("4", "125 درهم")
    for product, times in (("khalas", 3), ("date-syrup", 1)):
        for _ in range(times):
            page.locator(f'[data-id="{product}"] .minus').click()
    page.reload()
    page.wait_for_function("document.querySelector('.plus').type === 'button'")
    assert page.locator(".bar").is_hidden() and "i=" not in page.url  # emptied stays empty


def test_back_from_the_form_keeps_the_other_product_that_was_chosen(phone, site):
    publish_call_shop(phone)
    page = site.new_page()
    page.goto(f"{site.base}/s/091?lang=en")
    plus(page, "khalas")
    language(page, "ur")
    plus(page, "date-syrup", 3)
    page.locator("[data-test=order-button]").click()
    page.wait_for_selector("#name")
    page.go_back()
    assert bar(page)[0] == "3" and page.locator(".p.in").get_attribute("data-id") == "date-syrup"


def test_a_new_price_sends_no_whatsapp_message_until_the_buyer_has_seen_it(phone, site):
    publish_call_shop(phone, **WA)
    page = site.new_page()
    page.goto(f"{site.base}/s/092?lang=en")
    plus(page, "khalas", 2)
    assert bar(page) == ("2", "70 AED")
    publish_call_shop(phone, **WA, **DEARER)
    page.locator("[data-test=order-button]").click()
    page.locator("[data-test=changed]").wait_for()
    assert "A price or a product changed" in page.locator("[data-test=changed]").inner_text()
    assert site.sent == [] and bar(page) == ("2", "110 AED")
    page.locator("[data-test=order-button]").click()
    page.wait_for_selector("#wa")
    assert "المجموع: 110 درهم" in site.sent[0]


def test_a_new_price_stores_no_order_until_the_buyer_has_seen_it(phone, site):
    publish_call_shop(phone)
    page = site.new_page()
    page.goto(f"{site.base}/s/091?lang=en")
    plus(page, "khalas", 2)
    page.locator("[data-test=order-button]").click()
    page.wait_for_selector("#name")
    assert "70 AED" in page.locator(".o-lines").inner_text()
    fill(page)
    publish_call_shop(phone, **DEARER)
    page.locator("[data-test=send-request]").click()
    page.locator("[data-test=form-error]").wait_for()
    assert "A price or a product changed" in page.locator("[data-test=form-error]").inner_text()
    assert private_store.names("orders") == [] and "110 AED" in page.locator(".o-lines").inner_text()
    assert page.input_value("#name") == "Test Buyer"
    page.locator("[data-test=send-request]").click()
    page.wait_for_selector("[data-test=order-status]")
    assert [(o["price_value"], o["quantity"]) for o in orders.all_orders("S-91")] == [(55, 2)]


def test_back_and_send_again_is_one_order(phone, site):
    publish_call_shop(phone)
    page = site.new_page()
    page.goto(f"{site.base}/s/091?lang=en")
    page.goto(f"{site.base}/o/091?p=khalas&lang=en")
    for _ in range(2):
        fill(page)
        page.locator("[data-test=send-request]").click()
        page.wait_for_selector("[data-test=order-status]")
        page.go_back()
        page.wait_for_selector("#name")
    assert len(private_store.names("orders")) == 1
    # A new order from the shop is a new order, not the last one again.
    page.goto(f"{site.base}/s/091?lang=en")
    plus(page, "khalas")
    page.locator("[data-test=order-button]").click()
    page.wait_for_selector("#name")
    fill(page)
    page.locator("[data-test=send-request]").click()
    page.wait_for_selector("[data-test=order-status]")
    assert len(private_store.names("orders")) == 2


def test_a_reply_that_never_came_and_a_form_opened_again_is_one_order(phone, site):
    publish_call_shop(phone)
    page = site.new_page()
    page.goto(f"{site.base}/s/091?lang=en")
    page.goto(f"{site.base}/o/091?p=khalas&lang=en")
    fill(page)

    def lose(route):
        assert route.fetch(max_redirects=0).status == 303  # stored; the buyer never hears of it
        route.abort()

    page.route("**/api/orders", lose)
    page.locator("[data-test=send-request]").click(no_wait_after=True)
    page.wait_for_timeout(1500)
    page.unroute("**/api/orders")
    assert len(private_store.names("orders")) == 1
    page.goto(f"{site.base}/o/091?p=khalas&lang=en")
    fill(page)
    page.locator("[data-test=send-request]").click()
    page.wait_for_selector("[data-test=order-status]")
    assert private_store.names("orders") == [f"orders/{page.locator('[data-test=order-code]').inner_text()}.json"]


def test_the_order_page_opens_again_only_when_something_changed(phone, site):
    """It reloaded under a screen reader every 30 seconds. Now it asks quietly; without scripts it still reloads."""
    publish_call_shop(phone)
    code, r = place_request(phone)
    assert r.status_code == 303, r.text
    page = site.new_page()
    page.clock.install()
    page.goto(f"{site.base}/o/{code}?lang=en")
    assert page.locator("meta[http-equiv=refresh]").count() == 0
    page.evaluate("window.same = true")
    with page.expect_response(re.compile(rf"/o/{code}")):
        page.clock.run_for(31_000)
    page.wait_for_timeout(500)
    assert page.evaluate("window.same") is True and page.locator("main").get_attribute("data-stage") == "waiting"
    orders.answer(seller_code="S-91", code=code, status="accepted")
    page.clock.run_for(31_000)
    page.wait_for_selector("main[data-stage=accepted]", timeout=10_000)
    assert page.evaluate("window.same") is True  # drawn from the page it had just fetched, not loaded a second time


def test_her_yes_is_shown_even_if_the_next_request_would_fail(phone, site):
    """In a hall with poor signal the page heard her yes, loaded itself again and could leave the browser's "no internet"
    page on the big screen. What it draws in place must be the page a fresh load gives, title and all."""
    publish_call_shop(phone)
    code, r = place_request(phone)
    assert r.status_code == 303, r.text
    page = site.new_page()
    page.clock.install()
    page.goto(f"{site.base}/o/{code}?lang=en")
    page.route("**/*", lambda route: route.abort() if route.request.is_navigation_request() else route.continue_())
    orders.answer(seller_code="S-91", code=code, status="accepted")
    page.clock.run_for(4_000)
    page.wait_for_selector("main[data-stage=accepted]", timeout=10_000)
    fresh = site.new_page()
    fresh.goto(f"{site.base}/o/{code}?lang=en")
    fresh.wait_for_selector("main[data-stage=accepted]")
    words = "[document.title, document.body.innerText, document.documentElement.lang, document.querySelector('main').dataset.v]"
    assert page.evaluate(words) == fresh.evaluate(words)
    head = "[...document.head.querySelectorAll('meta,link,style')].map((e) => e.outerHTML).join('')"
    assert page.evaluate(head) == fresh.evaluate(head)


def test_a_slow_old_reply_never_replaces_her_newer_answer(phone, site):
    """Every reply takes ten seconds, and the first one, still "waiting", arrives last."""
    publish_call_shop(phone)
    code, _ = place_request(phone)
    page = site.new_page()
    page.goto(f"{site.base}/o/{code}?lang=en")
    page.evaluate("""() => { const real = fetch; let n = 0; window.fetch = (...a) => { const me = ++n; return real(...a).then((r) => r.text()).then((t) =>
        new Promise((ok) => setTimeout(() => { window.last = me; ok(new Response(t)); }, me === 1 ? 24000 : 10000))); }; }""")
    page.wait_for_timeout(4_500)
    orders.answer(seller_code="S-91", code=code, status="accepted")
    page.wait_for_selector("main[data-stage=accepted]", timeout=25_000)
    page.wait_for_function("window.last === 1", timeout=30_000)
    page.wait_for_timeout(300)
    assert page.locator("main").get_attribute("data-stage") == "accepted"


def test_a_stored_order_empties_the_shops_list(phone, site):
    """After one finished order, "Back to the shop" kept the old list: one tap on + ordered two boxes."""
    publish_call_shop(phone)
    code, r = place_request(phone)
    assert r.status_code == 303, r.text
    page = site.new_page()
    page.goto(f"{site.base}/s/091?lang=en")
    page.evaluate("sessionStorage.setItem('silah_items_091', '[1]')")
    page.goto(f"{site.base}/o/{code}?lang=en")
    page.wait_for_selector("main[data-stage=waiting]")
    assert page.evaluate("sessionStorage.getItem('silah_items_091')") is None
