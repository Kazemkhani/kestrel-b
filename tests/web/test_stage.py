"""The hall screen in a real browser: its pictures on a wall and on a phone, and the live screen fed by a scripted
answer to GET /api/stage (a dropped network, a late opening, a wrong key). tests/phone/test_stage_screen.py feeds it
from the real server."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from server import catalogue, stage

from tests.web.test_design import BUDGET, SHOTS, base, browser, compare  # noqa: F401 - fixtures

SIZES = {"wall": (1920, 1080), "phone": (390, 844), "small": (360, 640), "desk": (1440, 900)}
SAYS = {"idle": "When her phone rings, her shop begins.", "back": "Is all of this right?", "yes": "She said yes.",
        "open": "Her shop is open."}
KEY = "S-91.stage.1798000000." + "a" * 64
PHASE = "() => HALL.call.ph_"


@pytest.mark.parametrize("state", SAYS)
@pytest.mark.parametrize("size", SIZES)
def test_every_picture_of_the_call_fits_and_can_be_read(base, browser, size, state):  # noqa: F811
    width, height = SIZES[size]
    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce", locale="en-GB",
                              is_mobile=width < 500, has_touch=width < 500)
    page = ctx.new_page()
    done, errors = [], []
    page.on("requestfinished", lambda r: done.append(r))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/stage?quiet=1&state={state}", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(600)
    assert errors == []
    assert page.evaluate(PHASE) == state and SAYS[state] in page.locator(".say").inner_text().replace("\n", " ")
    assert page.locator("[data-test=foot]").inner_text().startswith("Rehearsal. Sample seller, machine voice.")
    assert page.evaluate("[document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight - innerHeight]") == [0, 0]
    if size == "wall":
        small = page.evaluate("""() => [...document.querySelectorAll('.cs *')].filter(e => e.checkVisibility({visibilityProperty: true, opacityProperty: true}) &&
            [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !e.closest('svg') && parseFloat(getComputedStyle(e).fontSize) < 26)
            .map(e => e.textContent)""")
        assert small == [], f"too small for a hall: {small}"
    small = page.evaluate("[...document.querySelectorAll('button, .go')].filter(e => e.offsetParent).map(e => e.getBoundingClientRect().height).filter(h => h && h < 44)")
    assert size == "desk" or small == [], small  # the wall's picture is scaled to a laptop; there the keys do the work
    # The open shop also shows Urdu, whose own face weighs 162 KB (a wall is on a cable or a laptop's own connection).
    assert sum(r.sizes()["responseBodySize"] for r in done) < BUDGET + (170 * 1024 if state == "open" else 0)
    SHOTS.mkdir(parents=True, exist_ok=True)
    shot = SHOTS / f"stage-{state}-{size}.png"
    page.screenshot(path=str(shot))
    ctx.close()
    problem = compare(shot, shot.name) if size in ("wall", "phone") else None
    assert problem is None, problem


@pytest.mark.parametrize("size", ["phone", "small"])
def test_six_tags_on_a_phone_do_not_touch(base, browser, size):  # noqa: F811
    width, height = SIZES[size]
    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page.goto(f"{base}/stage?quiet=1&state=twelve", wait_until="networkidle")
    page.wait_for_timeout(400)
    boxes = page.evaluate("[...document.querySelectorAll('.tag, .sub')].map(e => e.getBoundingClientRect()).map(r => [r.top, r.bottom]).sort((a, b) => a[0] - b[0])")
    assert len(boxes) == 7 and all(a[1] <= b[0] + 1 for a, b in zip(boxes, boxes[1:])), boxes
    assert "and 6 more" in page.locator(".sub").inner_text()
    assert not re.search(r"\d[\d\s]{6,}\d", page.locator(".cs").inner_text())
    page.close()


# ---------- the live screen, fed by a scripted server ----------

UAE = timezone(timedelta(hours=4))
S = catalogue.standin_seller()
PRODS = [{"name_quote": p["quotes"]["name"], "price_quote": p["quotes"]["price"], "names": p["names"],
          "unit_label": p.get("unit_label") or {}, "price": {"value": p["price"]["value"]}} for p in S["products"][:2]]
QUOTES = [{"name_quote": p["name_quote"], "price_quote": p["price_quote"]} for p in PRODS]
PLACED = {"type": "call_placed", "name": "Umm Saeed", "name_ar": "أم سعيد", "no_face": True}
HEARD = {"type": "heard", "words_ar": S["transcript_ar"] + " رقمي +971 000 004 567", "products": QUOTES}
DRAFT = {"type": "draft", "products": PRODS}
PUBLISHED = {"type": "published", "shop_pages": ["/s/091"], "languages": ["ar", "en"]}


class Feed:
    """GET /api/stage, played by the test: say() adds an event, down drops the network."""

    def __init__(self):
        self.events, self.down, self.asked = [], False, []

    def say(self, event, age=0):
        at = (datetime.now(UAE) - timedelta(seconds=age)).isoformat()
        self.events.append({"seq": 101 + len(self.events), "at": at, **event})

    def answer(self, route):
        self.asked.append(route.request.url)
        if self.down:
            return route.abort()
        if route.request.headers.get("x-silah-stage") != KEY:
            return route.fulfill(status=404, json={"error": "not_found"})
        after = int(route.request.url.split("after=")[1])
        out = {"now": datetime.now(UAE).isoformat(), "events": [e for e in self.events if e["seq"] > after]}
        if any(e["type"] == "published" for e in self.events):
            out["qr"] = stage.sticker_svg("/s/091")
        return route.fulfill(json=out)


@pytest.fixture()
def live(base, browser):  # noqa: F811
    ctx = browser.new_context(viewport={"width": 1920, "height": 1080}, locale="en-GB")
    feed, errors, urls = Feed(), [], []
    page = ctx.new_page()
    page.route("**/api/stage?**", feed.answer)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: urls.append(r.url))

    def open_page(key=KEY):
        page.goto(f"{base}/stage#{key}")
        return page

    yield open_page, feed
    ctx.close()
    assert errors == []
    assert not any("S-91" in u for u in urls), "the key reached an address the server sees"


def until(page, phase, seconds=15):
    page.wait_for_function("p => HALL.call.ph_ === p", arg=phase, timeout=seconds * 1000)


def test_a_live_call_from_the_first_ring_to_her_open_shop(live):
    open_page, feed = live
    page = open_page()
    page.wait_for_timeout(600)
    assert page.evaluate(PHASE) == "idle"
    assert page.locator("[data-test=foot]").inner_text().startswith("Live call. She agreed to this screen.")
    assert page.locator(".cs [data-start]").count() == 0
    for key in ("Space", "r", "1", "5", "6"):  # the rehearsal's keys can never cover a real call
        page.keyboard.press(key)
    assert page.evaluate(PHASE) == "idle"
    feed.say(PLACED)
    until(page, "ring")
    assert "Silah is calling Umm Saeed." in page.locator(".say").inner_text().replace("\n", " ").replace(" ", " ")
    for key in ("Space", "3", "6"):
        page.keyboard.press(key)
    page.evaluate("HALL.start(); HALL.go('yes'); HALL.scene(6)")  # the second lock, under the keys
    page.wait_for_timeout(300)
    assert page.evaluate(PHASE) == "ring"
    page.keyboard.press("a")
    assert page.evaluate(PHASE) == "talk"
    assert page.locator(".her img").count() == 0 and page.locator(".her .ini").inner_text() == "س"
    feed.say(HEARD)
    until(page, "heard")
    feed.say(DRAFT)
    feed.say(PUBLISHED)  # her yes arrives while her words are still being played: it waits for them
    page.wait_for_timeout(1500)
    assert page.evaluate(PHASE) == "heard"
    until(page, "yes", 25)
    until(page, "open", 8)
    assert page.locator(".lgs button").all_inner_texts() == ["العربية", "English"]  # only what her page really has
    assert page.locator(".sticker svg").is_visible()
    assert page.locator(".tag.priced").count() == 2
    assert not re.search(r"[0-9٠-٩]([\s-]?[0-9٠-٩]){6,}", page.locator(".cs").inner_text())


def test_a_phone_number_the_server_missed_is_blanked_on_the_screen(live):
    """The second lock: the feed is already masked (tests/phone/test_stage.py), and the page masks it again."""
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    quote = PRODS[0]["name_quote"]
    feed.say({"type": "heard", "words_ar": f"عندنا {quote} رقمي +971 000 004 567 {QUOTES[0]['price_quote']}.", "products": QUOTES[:1]})
    until(page, "heard")
    words = page.locator(".phrase").text_content()
    assert "•••" in words and "004 567" not in words, words


def test_a_dropped_network_keeps_the_picture_and_then_plays_her_words(live):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    page.keyboard.press("a")
    feed.down = True
    page.wait_for_function("document.querySelector('.cs').classList.contains('is-slow')", timeout=10000)
    assert page.evaluate(PHASE) == "talk" and "Reconnecting. The call goes on." in page.locator(".net").inner_text()
    feed.say(HEARD)
    feed.say(DRAFT)
    feed.down = False
    until(page, "heard")
    assert not page.evaluate("document.querySelector('.cs').classList.contains('is-slow')")
    until(page, "back", 25)


def test_a_screen_opened_late_goes_straight_to_the_newest_picture(live):
    open_page, feed = live
    for age, event in ((60, PLACED), (30, HEARD), (25, DRAFT)):
        feed.say(event, age)
    page = open_page()
    until(page, "back", 3)
    page.wait_for_function("document.querySelector('.clock').textContent.startsWith('1:0')", timeout=3000)  # drawn on the next frame
    feed.say(PUBLISHED)
    until(page, "yes", 5)


def test_a_price_goes_to_its_own_product_when_the_lists_differ(live):
    """The server left the first product out of the draft: its price must never land on the wrong tag."""
    open_page, feed = live
    page = open_page()
    for event in (PLACED, HEARD, {"type": "draft", "products": PRODS[1:]}):
        feed.say(event)
        page.wait_for_timeout(1200)
    until(page, "back")
    tags = page.locator(".tag")
    assert tags.count() == 1 and PRODS[1]["name_quote"] in tags.first.inner_text() and "30" in tags.first.inner_text()


def test_what_made_no_shop_leaves_the_wall(live):
    open_page, feed = live
    page = open_page()
    for event in (PLACED, HEARD, {"type": "ask_again"}):
        feed.say(event)
        page.wait_for_timeout(1200)
    until(page, "again")
    assert page.locator(".tag").count() == 0


def test_no_sticker_yet_means_no_code(live):
    open_page, feed = live
    for event in (PLACED, HEARD, DRAFT, dict(PUBLISHED, shop_pages=[])):
        feed.say(event, 20)
    page = open_page()
    until(page, "open", 8)
    assert "Her shop is ready." in page.locator(".say").inner_text()
    assert page.locator(".sticker svg").count() == 0


def test_a_wrong_key_rests_and_stops_asking(live):
    open_page, feed = live
    page = open_page("S-92.stage.1.bad")
    page.wait_for_timeout(1500)
    asked = len(feed.asked)
    page.wait_for_timeout(2500)
    assert asked == 1 == len(feed.asked) and page.evaluate(PHASE) == "idle"


def test_leaving_a_live_call_takes_two_presses(live):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    page.keyboard.press("Shift+R")
    page.wait_for_timeout(300)
    assert page.evaluate(PHASE) == "ring" and page.locator(".ask-reh").is_visible()
    page.keyboard.press("Shift+R")
    page.wait_for_function("document.body.classList.contains('rehearsal')", timeout=5000)
    assert "Rehearsal." in page.locator("[data-test=foot]").inner_text()


def test_the_rehearsal_plays_on_from_any_scene(base, browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(base + "/stage", wait_until="networkidle")
    page.keyboard.press("Space")
    assert page.evaluate(PHASE) == "ring"
    page.keyboard.press("3")
    until(page, "heard", 3)
    page.keyboard.press("5")
    until(page, "yes", 3)
    until(page, "open", 6)
    assert page.locator(".lgs button").count() == 7
    page.keyboard.press("7")
    assert page.evaluate(PHASE) == "idle"
    page.close()
