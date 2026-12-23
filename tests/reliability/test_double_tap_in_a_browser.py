"""A buyer's thumb, in a real browser on slow storage: three taps on Send, one order, and the page that says so."""

from __future__ import annotations

import os

import pytest
from playwright.sync_api import sync_playwright

from scripts.browser import launch
from server import orders
from tests.phone.conftest import publish_call_shop
from tests.reliability.conftest import PRIVATE


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_three_taps_on_send_make_one_order(online, serve, lang):
    phone, world = online()
    publish_call_shop(phone)
    base = serve()
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(f"{base}/s/091?lang={lang}")
        page.goto(f"{base}/o/091?p=khalas&lang={lang}")
        page.fill('[name="name"]', "Test Buyer")
        page.fill('[name="phone"]', "+1 555 000 0009")
        page.check('[name="consent"]')
        sent = []
        page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
        world.slow = {"orders/": 0.5}
        page.evaluate("""() => { const send = document.querySelector('[data-test="send-request"]');
                          for (const ms of [0, 150, 300]) setTimeout(() => send.click(), ms); }""")
        page.locator('[data-test="order-status"]').wait_for(timeout=20_000)
        page.wait_for_load_state()
        world.slow = {}
        shown = page.locator('[data-test="order-code"]').inner_text()
        if folder := os.environ.get("SILAH_SHOTS"):
            page.wait_for_timeout(1000)  # the page change is animated
            page.screenshot(path=f"{folder}/double-tap-{lang}-390.png", full_page=True)
        browser.close()
    assert len(sent) >= 2, "the browser sent the form once: this test no longer tries what it says"
    assert world.names(PRIVATE, "orders/") == [f"orders/{shown}.json"]
    assert orders.get(shown)["status"] == "waiting"
