"""WP-13 unit 1 in a real browser: /s/000 and its demo-order page at 390x844 and 1280x720."""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from scripts.browser import launch

ROOT = Path(__file__).resolve().parents[2]
BAND = "STAND-IN DATA, NOT A RESULT"
VIEWPORTS = [(390, 844), (1280, 720)]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base():
    port = free_port()
    env = dict(os.environ, OFFLINE="1", SILAH_SITE="web", SILAH_VISITOR_KEY="a key used only by these tests")
    env.pop("SILAH_REGISTRY_PATH", None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/healthz", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    yield url
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = launch(p)
        yield b
        b.close()


def open_page(browser, base, width, height, locale="en-GB"):
    context = browser.new_context(viewport={"width": width, "height": height}, locale=locale)
    page = context.new_page()
    problems = []
    page.route(re.compile(r"^(?!%s/).*" % re.escape(base)), lambda r: (problems.append(r.request.url), r.abort()))
    page.on("console", lambda m: m.type == "error" and problems.append("console: " + m.text))
    page.on("pageerror", lambda e: problems.append(f"page error: {e}"))
    return context, page, problems


@pytest.mark.parametrize("width,height", VIEWPORTS)
@pytest.mark.parametrize("lang", ["en", "ar", "hi", "ur", "ml", "ru", "zh"])
def test_shop_page_shows_her_shop_the_button_and_one_footer_line(browser, base, width, height, lang):
    context, page, problems = open_page(browser, base, width, height)
    page.goto(f"{base}/s/000?lang={lang}")
    assert page.locator("[data-test=band]").count() == 0
    assert page.locator("[data-test=stall-name]").is_visible()
    assert page.locator("input[type=radio]").count() == 0
    assert not page.locator("[data-test=order-button]").is_visible()  # nothing chosen: no bar
    page.locator(".plus").first.click()
    assert page.locator("[data-test=order-button]").is_visible()
    assert page.locator("[data-test=price]").count() == 4
    assert page.locator("html").get_attribute("dir") == ("rtl" if lang in ("ar", "ur") else "ltr")
    assert page.locator("[data-test=foot]").count() == 1
    assert page.locator("[data-test=voice-audio]").count() == 1
    assert page.locator("[data-test=listen-button]").is_visible()
    no_sideways_scroll = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert no_sideways_scroll
    assert problems == []
    context.close()


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_order_button_shows_the_arabic_order_text_not_whatsapp(browser, base, lang):
    context, page, problems = open_page(browser, base, 390, 844)
    page.goto(f"{base}/s/000?lang={lang}")
    page.locator('[data-id="khalas-dates"] .plus').click(click_count=2)
    page.locator('[data-id="luqaimat"] .plus').click()
    assert re.sub(r"\D", "", page.locator("[data-sum]").inner_text()) == "70"
    page.locator("[data-test=order-button]").click()
    page.wait_for_url(re.compile(r"/o/000\?i=khalas-dates:2,luqaimat:1&"))
    message = page.locator("[data-test=order-text]")
    assert message.is_visible()
    assert "السلام عليكم" in message.inner_text()
    assert re.search(r"S00-[2-9A-HJ-NP-Z]{6}", message.inner_text())
    assert page.locator("[data-test=band]").count() == 0
    href = page.locator("[data-test=open-whatsapp]").get_attribute("href")
    assert re.match(r"https://wa\.me/\?text=%D8", href)  # no digits after wa.me/: he sends it to himself
    assert problems == []
    context.close()


def test_phone_in_arabic_opens_the_arabic_page(browser, base):
    context, page, problems = open_page(browser, base, 390, 844, locale="ar-AE")
    page.goto(f"{base}/s/000")
    page.wait_for_url(re.compile(r"lang=ar"))
    assert page.locator("html").get_attribute("lang") == "ar"
    assert problems == []
    context.close()


def test_without_javascript_plus_still_orders_one(browser, base):
    context = browser.new_context(viewport={"width": 390, "height": 844}, java_script_enabled=False)
    page = context.new_page()
    page.goto(f"{base}/s/000?lang=en")
    assert not page.locator(".bar").is_visible() and not page.locator(".minus").first.is_visible()
    assert page.locator("audio.nojs").is_visible()  # her voice, with the browser's own player
    page.locator(".lang summary").click()
    assert page.locator('.lang a[lang="ur"]').is_visible()  # the language control opens by itself
    page.locator(".lang summary").click()
    page.locator('[data-id="date-syrup"] .plus').click()
    page.wait_for_url(re.compile(r"/o/000\?.*p=date-syrup"))
    assert "دبس تمر، القارورة" in page.locator("[data-test=order-text]").inner_text()
    context.close()


def test_the_counter_goes_from_none_to_twenty_and_the_bar_goes_with_the_last_box(browser, base):
    context, page, problems = open_page(browser, base, 390, 844)
    page.goto(f"{base}/s/000?lang=en")
    row = page.locator('[data-id="fard-dates"]')
    for _ in range(20):
        assert row.locator(".plus").get_attribute("aria-disabled") == "false"
        row.locator(".plus").click()
    assert row.locator(".plus").get_attribute("aria-disabled") == "true"  # and says so, instead of doing nothing in silence
    row.locator(".plus").click(force=True)
    assert row.locator("output").inner_text() == "20" and page.locator("[data-sum]").inner_text() == "600 AED"
    page.reload()
    assert row.locator("output").inner_text() == "20"  # a reload keeps the basket
    for _ in range(20):
        row.locator(".minus").click()
    assert not page.locator("[data-test=order-button]").is_visible() and not row.locator(".minus").is_visible()
    assert problems == []
    context.close()


def test_a_change_of_language_keeps_the_basket_and_is_remembered(browser, base):
    context, page, problems = open_page(browser, base, 390, 844)
    page.goto(f"{base}/s/000?lang=en")
    page.locator('[data-id="khalas-dates"] .plus').click()
    page.locator(".lang summary").click()
    page.locator('.lang a[data-lang="ru"]').click()
    page.wait_for_url(re.compile(r"lang=ru"))
    assert page.locator('[data-id="khalas-dates"] output').inner_text() == "1"
    page.goto(f"{base}/s/000")
    page.wait_for_url(re.compile(r"lang=ru"))  # his choice, before the phone's own language
    assert problems == []
    context.close()


def test_her_voice_plays_in_place_with_her_words_and_the_product_they_name(browser, base):
    context, page, problems = open_page(browser, base, 360, 640)
    page.goto(f"{base}/s/000?lang=en")
    before = page.locator('[data-id="khalas-dates"]').bounding_box()
    page.evaluate("() => { const a = document.querySelector('[data-test=voice-audio]'); a.muted = true; }")
    page.locator("[data-play]").click()
    page.wait_for_function("document.querySelector('[data-play]').getAttribute('aria-pressed') === 'true'")
    page.evaluate("document.querySelector('[data-test=voice-audio]').currentTime = 6")
    page.wait_for_function("document.querySelector('[data-said]').textContent.includes('thirty-five dirhams')")
    assert "said" in page.locator('[data-id="khalas-dates"]').get_attribute("class").split()
    assert page.locator('[data-id="khalas-dates"]').bounding_box() == before  # nothing below her moves
    page.locator("[data-play]").click()
    page.wait_for_function("document.querySelector('[data-said]').hidden")
    assert page.locator("[data-test=stall-name]").is_visible() and problems == []
    context.close()


def test_after_whatsapp_opens_the_page_turns_to_night_and_a_reload_keeps_the_order(browser, base):
    context, page, _ = open_page(browser, base, 390, 844)
    page.goto(f"{base}/o/000?i=khalas-dates:2&lang=en")
    code = page.locator("main").get_attribute("data-code")
    assert not page.locator("[data-test=order-gone]").is_visible()
    page.evaluate("document.addEventListener('click', e => { if (e.target.closest('[data-wa]')) e.preventDefault(); })")
    page.locator("[data-test=open-whatsapp]").click()
    page.locator("[data-test=order-gone]").wait_for(state="visible")
    night = page.locator("[data-test=order-gone]")
    assert "Silah does not see your chat." in night.inner_text() and code in night.inner_text()
    assert not page.locator("[data-test=order-text]").is_visible()
    page.reload()
    assert page.locator("main").get_attribute("data-code") == code and night.is_visible()
    context.close()


def test_the_twin_steps_by_hand_and_switches_his_language(browser, base):
    """The twin on its own page: the next button moves a step; on the shop step his language changes on a tap."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB", reduced_motion="reduce")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/twin")
    twin = page.locator("[data-twin]")
    assert twin.get_attribute("data-step") == "1"  # reduced motion: nothing plays by itself
    page.locator("[data-next]").click()
    assert twin.get_attribute("data-step") == "2"
    page.locator("[data-go='5']").click()
    assert page.locator(".sp-shop[data-blang=ml]").is_visible()
    page.locator("[data-blang-chip=hi]").click()
    assert page.locator(".sp-shop[data-blang=hi]").is_visible()
    assert not page.locator(".sp-shop[data-blang=ml]").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
    context.close()


@pytest.mark.parametrize("arrives", [True, False], ids=["late", "never"])
def test_a_plus_pressed_before_the_script_has_arrived(browser, base, arrives):
    """On a slow phone the plus shows before shop.js runs. The press used to send an order for one straight away."""
    context, page, _ = open_page(browser, base, 390, 844)
    held = []
    page.route("**/shop/shop.js", lambda r: held.append(r))
    page.goto(f"{base}/s/000?lang=en", wait_until="commit")
    page.locator('[data-id="date-syrup"] .plus').click(no_wait_after=True)
    page.locator('[data-id="date-syrup"] .plus').click(no_wait_after=True)
    page.wait_for_timeout(400)
    assert "/s/000" in page.url
    if arrives:
        held[0].continue_()
        page.wait_for_selector(".bar:not([hidden])")
        assert page.locator('[data-id="date-syrup"] output').inner_text() == "2" and "/s/000" in page.url
    else:  # the plain button works again, as without scripts
        held[0].abort()
        page.wait_for_url(re.compile(r"/o/000\?.*p=date-syrup"))
    context.close()


def test_a_plus_pressed_before_the_page_moves_to_the_phones_own_language_is_kept(browser, base):
    context, page, _ = open_page(browser, base, 390, 844, locale="ar-AE")
    held = []
    page.route("**/shop/shop.js", lambda r: held.append(r) if not held else r.continue_())
    page.goto(f"{base}/s/000", wait_until="commit")
    page.locator('[data-id="fard-dates"] .plus').click(no_wait_after=True)
    held[0].continue_()
    page.wait_for_url(re.compile(r"lang=ar"))
    page.wait_for_selector(".bar:not([hidden])")
    assert page.locator('[data-id="fard-dates"] output').inner_text() == "1"
    context.close()


@pytest.mark.parametrize("lang", ["en", "ar", "hi", "ur", "ml", "ru", "zh"])
@pytest.mark.parametrize("width,height", [(390, 844), (360, 640)])
def test_the_order_bar_with_text_at_twice_the_size(browser, base, lang, width, height):
    context, page, _ = open_page(browser, base, width, height)
    page.goto(f"{base}/s/000?lang={lang}")
    page.add_style_tag(content="html{font-size:200%}")
    page.locator('[data-id="khalas-dates"] .plus').click(click_count=2)
    page.locator('[data-id="luqaimat"] .plus').click()
    page.wait_for_timeout(500)
    box = page.locator(".bar").bounding_box()
    assert box["height"] <= 230, box  # it was about 80 per cent of the screen in English, one letter to a line
    broken = page.evaluate("""() => { const go = document.querySelector('.bar-go'), r = document.createRange(), out = [];
        const walk = document.createTreeWalker(go, NodeFilter.SHOW_TEXT);
        while (walk.nextNode()) for (const m of walk.currentNode.data.matchAll(/[^\\s]+/g)) {
            r.setStart(walk.currentNode, m.index); r.setEnd(walk.currentNode, m.index + m[0].length);
            if (document.documentElement.lang !== 'zh' && new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1) out.push(m[0]) }
        return out }""")
    assert broken == [], broken
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    last = page.evaluate("() => { scrollTo(0, document.body.scrollHeight); return document.querySelector('[data-test=foot]').getBoundingClientRect().bottom }")
    assert last <= page.locator(".bar").bounding_box()["y"] + 1  # the bar never covers the end of the page
    context.close()
