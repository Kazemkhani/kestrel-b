"""The hall screen in a real browser: its pictures on a wall and on a phone, and the live screen fed by a scripted
answer to GET /api/stage (a dropped network, a late opening, a wrong key). tests/phone/test_stage_screen.py feeds it
from the real server."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest

from server import catalogue, stage, wall

from tests.server.test_wall import NUMBERS, PLAIN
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


@pytest.mark.parametrize("size", SIZES)
def test_the_start_button_can_be_pressed_all_over(base, browser, size):  # noqa: F811
    width, height = SIZES[size]
    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page.goto(f"{base}/stage", wait_until="networkidle")
    covered = page.evaluate("""() => { const b = document.querySelector('.cs .start'), r = b.getBoundingClientRect(), out = [];
        for (let x = 1; x < 20; x++) for (let y = 1; y < 10; y++) { const e = document.elementFromPoint(r.x + r.width * x / 20, r.y + r.height * y / 10);
            if (!b.contains(e)) out.push([x, y, e && e.className]) } return out }""")
    assert covered == []
    page.locator(".cs .start").click(timeout=3000)
    page.wait_for_function("() => HALL.call.ph_ !== 'idle'", timeout=5000)
    page.close()


@pytest.mark.parametrize("size", SIZES)
def test_the_rehearsal_says_in_small_english_what_her_voice_is_saying(base, browser, size):  # noqa: F811
    width, height = SIZES[size]
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(f"{base}/stage?quiet=1", wait_until="networkidle")
    caps = page.evaluate("DATA.caps")
    assert len(caps) == 12 and caps[3][1] == "the one-kilo box for thirty-five dirhams."
    page.evaluate("HALL.scene(2)")
    page.wait_for_function("() => { const c = document.querySelector('.sub .cap'); return c && c.textContent === DATA.caps[2][1] }", timeout=9000)
    fits = page.evaluate("""() => { const c = document.querySelector('.sub .cap'), own = c.textContent, out = [];
        for (const [, words] of DATA.caps) { c.textContent = words; const r = document.createRange(); r.selectNodeContents(c); const b = r.getBoundingClientRect();
            const hit = [...document.querySelectorAll('.note, .clock, .her, .sil, .say')].filter(e => { const o = e.getBoundingClientRect(); return o.width && o.height && b.left < o.right && o.left < b.right && b.top < o.bottom - 1 && o.top < b.bottom - 1 });
            if (b.left < 0 || b.right > innerWidth || b.bottom > innerHeight || hit.length) out.push([words, hit.map(e => e.className)]) }
        c.textContent = own; return out }""")
    assert fits == []
    page.evaluate("HALL.go('back')")
    assert page.locator(".sub .cap").count() == 0  # the caption goes when she has finished
    page.close()


@pytest.mark.parametrize("size", ["phone", "small"])
def test_no_name_in_the_open_shop_breaks_inside_a_word(base, browser, size):  # noqa: F811
    width, height = SIZES[size]
    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page.goto(f"{base}/stage?quiet=1&state=open", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    langs = page.evaluate("[...document.querySelectorAll('.lgs button')].map(b => b.dataset.l)")
    assert len(langs) == 7
    for lang in langs:
        page.evaluate("l => document.querySelector(`.lgs button[data-l=${l}]`).click()", lang)
        page.wait_for_timeout(250)  # the language's own face may still be on its way
        page.evaluate("document.fonts.ready")
        names = page.evaluate("""() => [...document.querySelectorAll('.tag [data-nm]')].map(n => {
            const t = n.firstChild, broken = [...t.textContent.matchAll(/\\S+/g)].filter(m => { const r = document.createRange();
                r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); return new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1 });
            return {name: t.textContent, broken: broken.map(m => m[0]), cut: (() => { const r = document.createRange(), box = n.getBoundingClientRect(), tag = n.parentNode.getBoundingClientRect(); r.selectNodeContents(n);
                        return n.scrollHeight > n.clientHeight + 3 || r.getBoundingClientRect().width > box.width + .2 || box.top < tag.top || box.bottom > tag.bottom })(),
                    size: parseFloat(getComputedStyle(n).fontSize)} })""")
        assert len(names) == 4
        for n in names:
            assert (lang == "zh" or n["broken"] == []) and not n["cut"] and n["size"] >= 13, (lang, n)
    page.close()


# ---------- the live screen, fed by a scripted server ----------

UAE = timezone(timedelta(hours=4))
S = catalogue.standin_seller()
PRODS = [{"name_quote": p["quotes"]["name"], "price_quote": p["quotes"]["price"], "names": p["names"],
          "unit_label": p.get("unit_label") or {}, "price": {"value": p["price"]["value"]}} for p in S["products"][:2]]
QUOTES = [{"name_quote": p["name_quote"], "price_quote": p["price_quote"], "said": p["said"]}
          for p in stage.page_data()["prods"][:2]]
PLACED = {"type": "call_placed", "name": "Umm Saeed", "name_ar": "أم سعيد", "no_face": True}
HEARD = {"type": "heard", "products": QUOTES}
DRAFT = {"type": "draft", "products": PRODS}
PUBLISHED = {"type": "published", "shop_pages": ["/s/091"], "languages": ["ar", "en"]}


class Feed:
    """GET /api/stage, played by the test: say() adds an event, down drops the network, closed ends the key, stuck never
    answers the next request."""

    def __init__(self):
        self.events, self.down, self.asked, self.closed, self.stuck = [], False, [], False, 0

    def say(self, event, age=0):
        at = (datetime.now(UAE) - timedelta(seconds=age)).isoformat()
        self.events.append({"seq": 101 + len(self.events), "at": at, **event})

    def answer(self, route):
        self.asked.append(route.request.url)
        if self.down:
            return route.abort()
        if self.stuck:
            self.stuck -= 1
            return None
        if self.closed or route.request.headers.get("x-silah-stage") != KEY:
            return route.fulfill(status=404, json={"error": "not_found"})
        after = int(route.request.url.split("after=")[1])
        out = {"now": datetime.now(UAE).isoformat(), "name": "Umm Saeed", "name_ar": "أم سعيد", "events": [e for e in self.events if e["seq"] > after]}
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
    foot = page.locator("[data-test=foot]")
    page.wait_for_function("document.querySelector('[data-test=foot]').textContent")
    assert page.evaluate(PHASE) == "idle"
    assert foot.inner_text().startswith("Connected. Waiting for her call.")  # no call yet, so no word of one
    assert page.locator(".cs [data-start]").count() == 0
    for key in ("Space", "r", "1", "5", "6"):  # the rehearsal's keys can never cover a real call
        page.keyboard.press(key)
    assert page.evaluate(PHASE) == "idle"
    feed.say(PLACED)
    until(page, "ring")
    assert foot.inner_text().startswith("Live call. She agreed to this screen.")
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


@pytest.mark.parametrize("number", ["+971 000 004 567", *(NUMBERS[k] for k in ("in tens", "feminine", "and then", "English"))])
def test_a_phone_number_the_server_missed_is_blanked_on_the_screen(live, number):
    """The second lock: the feed is already masked (tests/phone/test_stage.py), and the page masks it again."""
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    name, price = PRODS[0]["name_quote"], QUOTES[0]["price_quote"]
    feed.say({"type": "heard", "products": [
        {"name_quote": f"{name} {number}", "price_quote": price, "said": [[f"عندنا {name} {number}", False], [price, True]]}]})
    until(page, "heard")
    words = page.locator(".cs").inner_text()
    assert "•••" in words and number not in words and " ".join(number.split()[1:]) not in words, words
    assert price in page.locator(".phrase").text_content()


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


def test_a_wrong_key_says_so_and_keeps_asking_slowly(live):
    """Until 23 Dec 2026 it rested under "Live call. She agreed to this screen." and never asked again: to the presenter
    it looked exactly like a good key waiting for the phone to ring."""
    open_page, feed = live
    page = open_page("S-92.stage.1.bad")
    page.locator(".pres", has_text="This key does not work. Open the stage again.").wait_for()
    assert page.locator("[data-test=foot]").inner_text() == "" and page.evaluate(PHASE) == "idle"
    page.keyboard.press("a")  # there is no call to answer
    page.wait_for_timeout(2500)
    assert len(feed.asked) == 1 and page.evaluate(PHASE) == "idle"
    page.wait_for_timeout(8500)
    assert len(feed.asked) == 2


def test_one_refusal_in_between_does_not_end_the_screen(live):
    open_page, feed = live
    page = open_page()
    for event in (PLACED, HEARD, DRAFT):
        feed.say(event, 20)
    until(page, "back")
    feed.closed = True
    until(page, "idle")
    feed.closed = False
    until(page, "back", 14)
    assert page.locator(".pres").inner_text() == "" and page.locator("[data-test=foot]").inner_text().startswith("Live call.")


def test_closing_the_stage_takes_her_words_off_the_wall(live):
    """She changes her mind during the read-back, and a teammate runs `python -m server.stage close`."""
    open_page, feed = live
    page = open_page()
    for event in (PLACED, HEARD, DRAFT):
        feed.say(event, 20)
    until(page, "back")
    feed.closed = True
    until(page, "idle", 5)
    text = page.locator(".cs").inner_text()
    assert "Live call" not in text and "Saeed" not in text and "35" not in text and page.locator(".tag").count() == 0
    assert "This key does not work" in page.locator(".pres").inner_text()


def test_a_call_started_by_hand_shows_her_name_and_answers_to_the_key(live):
    """No server/calls.py, so no call_placed: A works from the resting picture and the name comes with the feed."""
    open_page, feed = live
    page = open_page()
    page.wait_for_function("document.querySelector('[data-test=foot]').textContent")
    page.keyboard.press("a")
    assert page.evaluate(PHASE) == "talk" and page.locator(".her .ini").inner_text() == "س"
    feed.say(HEARD)
    until(page, "heard")


@pytest.mark.parametrize("state", ["ring", "talk", "heard", "back"])
def test_the_presenter_can_end_the_picture_in_every_state_before_her_yes(live, state):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    if state != "ring":
        page.keyboard.press("a")
        until(page, "talk")
    if state in ("heard", "back"):
        feed.say(HEARD)
        until(page, "heard")
    if state == "back":
        feed.say(DRAFT)
        until(page, "back", 25)
    page.keyboard.press("x")
    assert page.evaluate(PHASE) == ("fail" if state == "ring" else "ended")
    if state == "heard":  # the prices come after she has gone: nobody is asking her now
        feed.say(DRAFT)
        page.wait_for_timeout(1500)
        assert page.evaluate(PHASE) == "ended"
    if state != "ring":
        assert "The call ended. Nothing is online." in page.locator(".say").inner_text()


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("state", ["back", "twelve"])
def test_her_words_for_the_price_are_shown_whole(base, browser, size, state):  # noqa: F811
    page = browser.new_page(viewport=dict(zip(("width", "height"), SIZES[size])), reduced_motion="reduce")
    page.goto(f"{base}/stage?quiet=1&state={state}", wait_until="networkidle")
    page.wait_for_timeout(400)
    cut = page.evaluate("[...document.querySelectorAll('.tag .q')].filter(q => { const r = document.createRange(); r.selectNodeContents(q); return r.getBoundingClientRect().width > q.getBoundingClientRect().width }).map(q => q.textContent)")
    assert cut == [], cut
    page.close()


def test_x_can_never_take_back_her_yes_nor_do_anything_at_rest(live):
    open_page, feed = live
    page = open_page()
    page.wait_for_timeout(500)
    page.keyboard.press("x")
    assert page.evaluate(PHASE) == "idle"
    for event in (PLACED, HEARD, DRAFT):
        feed.say(event, 20)
    until(page, "back", 8)
    feed.say(PUBLISHED)
    until(page, "yes", 8)
    page.keyboard.press("x")
    until(page, "open", 8)
    page.keyboard.press("x")
    assert page.evaluate(PHASE) == "open"


def test_a_slow_answer_is_given_up_and_asked_for_again(live):
    open_page, feed = live
    feed.stuck = 1
    feed.say(PLACED)
    page = open_page()
    until(page, "ring", 9)  # 4 seconds, then a second request
    assert len(feed.asked) >= 2


@pytest.mark.parametrize("late", [[(HEARD, 14)], [(HEARD, 2), (DRAFT, 1), (dict(PUBLISHED, shop_pages=[]), 0)]], ids=["over 12 seconds", "three behind"])
def test_after_a_long_gap_it_goes_straight_to_the_newest_picture(live, late):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    feed.down = True
    page.wait_for_timeout(1500)
    for event, age in late:
        feed.say(event, age)
    feed.down = False
    page.wait_for_function("p => HALL.call.ph_ === p || p === 'heard' && HALL.call.el.sub.textContent.includes('Checking')",
                           arg="heard" if len(late) == 1 else "open", timeout=5000)
    assert not page.evaluate("HALL.call.playing")  # not one phrase after another


def test_her_words_can_never_become_part_of_the_page(live):
    open_page, feed = live
    page = open_page()
    bad = '<img src=x onerror="window.owned=1"><b>x</b>'
    feed.say(dict(PLACED, name=bad, name_ar=bad))
    until(page, "ring")
    feed.say({"type": "heard", "products": [{"name_quote": bad, "price_quote": bad, "said": [[bad, False], [bad, True]]}]})
    until(page, "heard")
    feed.say({"type": "draft", "products": [dict(PRODS[0], name_quote=bad, price_quote=bad, names={"ar": bad, "en": bad})]})
    until(page, "back", 25)
    assert page.evaluate("window.owned") is None
    assert page.locator(".say img, .tags img, .her img, .tags b b").count() == 0
    assert "<img src=x" in page.locator(".tag").first.inner_text()


def test_price_words_that_held_no_price_are_wiped_from_the_tag(live):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED, 20)
    feed.say(HEARD, 20)
    feed.say({"type": "draft", "products": [dict(PRODS[0], price_quote=None, price={"value": None}, unread=True), PRODS[1]]}, 20)
    until(page, "back")
    tag = page.locator(".tag").first.inner_text()
    assert QUOTES[0]["price_quote"] not in tag and "No price said" not in tag and "Ask" in tag, tag


def test_a_phrase_of_hers_is_never_longer_than_ten_words_on_the_page_either(live):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    price = QUOTES[0]["price_quote"]
    long = " ".join(f"كلمة{chr(0x0628 + n)}" for n in range(30))
    feed.say({"type": "heard", "products": [{"name_quote": "تمر", "price_quote": price, "said": [[long, False], [price, True]]}]})
    until(page, "heard")
    assert page.locator(".phrase span:not(.pr)").count() <= 11 and price in page.locator(".phrase").inner_text()  # ten and the ellipsis


def test_the_page_and_the_server_hide_the_same_things(base, browser):  # noqa: F811
    page = browser.new_page()
    page.goto(f"{base}/stage?quiet=1")
    texts = [f"خلاص {n} تمر" for n in NUMBERS.values()] + PLAIN + ["خلاص رقمي صفر خمسة عند بيتي. ودبس", "تمر وجوالي عند ولدي"]
    assert page.evaluate("texts => texts.map(SilahCall.hide)", texts) == [wall.hide(t) for t in texts]
    page.close()


LONG = "أم عبد الرحمن المنصوري الكبيرة"  # 30 characters: as long as `open` allows


@pytest.mark.parametrize("size", [(1920, 1080), (1280, 720), (390, 844), (360, 640)])
@pytest.mark.parametrize("name", ["أم سعيد", "أم عبد الرحمن المنصوري", LONG])
def test_the_ringing_line_fits_whatever_name_she_agreed_to(live, size, name):
    open_page, feed = live
    page = open_page()
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.wait_for_timeout(300)
    feed.say(dict(PLACED, name="Umm Abdulrahman Al Mansoori AA", name_ar=name))
    until(page, "ring")
    page.wait_for_timeout(300)
    boxes = page.evaluate("""() => [...document.querySelectorAll('.line p')].map(p => { const r = document.createRange();
        r.selectNodeContents(p); const b = r.getBoundingClientRect(); return [b.left, b.right, b.bottom] })""")
    assert all(b[0] >= 0 and b[1] <= size[0] and b[2] <= size[1] for b in boxes), boxes
    if size[0] > 1000:
        assert boxes[0][1] < boxes[1][0], boxes  # the two languages do not touch
        assert max(b[2] for b in boxes) <= page.locator("[data-test=foot]").bounding_box()["y"], boxes  # nor the label
    broken = page.evaluate("""() => [...document.querySelectorAll('.line p')].flatMap(p => { const n = p.firstChild, r = document.createRange();
        return [...n.data.matchAll(/[^\\s]+/g)].filter(m => { r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
            return new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1 }).map(m => m[0]) })""")
    assert broken == [], broken


WORDY = {"ar": "كيكة التمر الكبيرة بالجوز واللوز والعسل الطبيعي والزعفران الفاخر من مطبخ أم سعيد في ليوا",
         "en": "Large date cake with walnuts, almonds, natural honey and fine saffron from Umm Saeed's kitchen"}


@pytest.mark.parametrize("size", [(1920, 1080), (1280, 720), (390, 844), (360, 640)])
def test_a_very_long_name_never_moves_or_covers_a_price(live, size):
    open_page, feed = live
    page = open_page()
    page.set_viewport_size({"width": size[0], "height": size[1]})
    price = QUOTES[0]["price_quote"]
    feed.say(PLACED, 20)
    feed.say({"type": "heard", "products": [{"name_quote": WORDY["ar"], "price_quote": price}, QUOTES[1]]}, 20)
    feed.say({"type": "draft", "products": [dict(PRODS[0], name_quote=WORDY["ar"], names=WORDY), PRODS[1]]}, 20)
    look = """() => [...document.querySelectorAll('.tag')].map(t => { const at = s => { const e = t.querySelector(s), r = document.createRange();
        r.selectNodeContents(e); const b = e.getBoundingClientRect(), c = r.getBoundingClientRect();
        return e.checkVisibility() && c.height ? [b.left, b.top, b.right, b.bottom] : null };
        const b = t.getBoundingClientRect(); return {tag: [b.left, b.top, b.right, b.bottom], nm: at('.nm'), en: at('.en'), amt: at('.amt bdi'), q: at('.q')} })"""

    def check():
        page.wait_for_timeout(900)
        tags = page.evaluate(look)
        for t in tags:
            assert t["amt"] and t["amt"][3] <= t["tag"][3] + 1 and t["amt"][1] >= t["tag"][1], t
            for name in (t["nm"], t["en"]):  # beside the price, or above it
                assert name is None or name[3] <= t["amt"][1] + size[1] / 40 or name[2] <= t["amt"][0] + 2 or name[0] >= t["amt"][2] - 2, t
        if size[0] < 1000:
            assert tags[0]["tag"][3] <= tags[1]["tag"][1] + 1, tags

    until(page, "back")
    check()
    feed.say(PUBLISHED)
    until(page, "open", 10)
    check()


def test_leaving_a_live_call_takes_two_presses(live):
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    page.keyboard.press("Shift+R")
    page.wait_for_timeout(300)
    assert page.evaluate(PHASE) == "ring" and page.locator(".ask-reh").is_visible()
    page.wait_for_timeout(3200)  # the second press belongs to the first only for three seconds
    page.keyboard.press("Shift+R")
    page.wait_for_timeout(300)
    assert page.evaluate(PHASE) == "ring" and page.locator("body.live").count() == 1
    page.keyboard.press("Shift+R")
    page.wait_for_function("document.body.classList.contains('rehearsal')", timeout=5000)
    assert "Rehearsal." in page.locator("[data-test=foot]").inner_text()
    asked = len(feed.asked)
    page.wait_for_timeout(1500)
    assert len(feed.asked) == asked and "#" not in page.url


def test_the_rehearsal_opens_with_no_network_at_all(live):
    """The rescue for a network that never comes back. It used to reload the page, and showed the browser's own error."""
    open_page, feed = live
    page = open_page()
    feed.say(PLACED)
    until(page, "ring")
    page.keyboard.press("a")
    page.wait_for_load_state("networkidle")
    page.context.set_offline(True)
    feed.down = True
    page.wait_for_function("document.querySelector('.cs').classList.contains('is-slow')", timeout=10000)
    for _ in range(2):
        page.keyboard.press("Shift+R")
    page.wait_for_function("document.body.classList.contains('rehearsal')", timeout=3000)
    page.keyboard.press("3")
    until(page, "heard", 4)
    assert page.locator("[data-test=foot]").inner_text().startswith("Rehearsal. Sample seller, machine voice.")
    assert page.locator(".ask-reh").count() == 0 and page.locator(".cs .net").is_hidden()
    face = page.locator(".her img")
    assert face.is_visible() and face.evaluate("e => e.complete && e.naturalWidth > 0")
    page.keyboard.press("2")
    page.wait_for_function("!document.querySelector('[data-voice]').paused && document.querySelector('[data-voice]').currentTime > .3", timeout=5000)
    page.keyboard.press("5")
    until(page, "open", 8)
    assert page.locator(".sticker svg").is_visible() and page.locator(".lgs button").count() == 7
    page.context.set_offline(False)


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


LISTEN = """(() => { const link = AudioNode.prototype.connect; window.loud = () => 0;
    AudioNode.prototype.connect = function (to, ...rest) { if (to === this.context.destination) { const ear = this.context.createAnalyser();
            link.call(this, ear); const heard = new Float32Array(ear.fftSize); window.loud = () => { ear.getFloatTimeDomainData(heard); return Math.max(...heard.map(Math.abs)) } }
        return link.call(this, to, ...rest) } })()"""


def test_the_phone_rings_aloud_in_the_rehearsal_until_she_answers(base, browser):  # noqa: F811
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.add_init_script(LISTEN)
    page.goto(base + "/stage", wait_until="networkidle")
    page.keyboard.press("Space")
    page.wait_for_function("window.loud() > .02", timeout=4000)
    assert page.evaluate(PHASE) == "ring"
    page.keyboard.press("a")  # she answers in the middle of a ring
    page.wait_for_timeout(400)
    assert page.evaluate(PHASE) == "talk" and page.evaluate("window.loud()") < .001
    page.keyboard.press("Space")  # from the top again: it rings again
    page.wait_for_function("window.loud() > .02", timeout=4000)
    page.keyboard.press("7")
    page.wait_for_timeout(400)
    assert page.evaluate("window.loud()") < .001
    page.close()


def test_no_ring_is_played_over_a_live_call(live):
    """Her own phone rings in the room."""
    open_page, feed = live
    page = open_page()
    page.evaluate("() => { window.made = 0; const P = BaseAudioContext.prototype, real = P.createOscillator; P.createOscillator = function () { window.made++; return real.call(this) } }")
    page.keyboard.press("Space")
    feed.say(PLACED)
    until(page, "ring")
    page.wait_for_timeout(500)
    assert page.evaluate("window.made") == 0


def test_a_voice_the_browser_holds_back_is_not_silent_about_it(base, browser):  # noqa: F811
    """Safari refuses a sound that starts seconds after the key. If that ever happens the presenter is told, and S plays it."""
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.add_init_script("""const real = HTMLMediaElement.prototype.play; window.hold = true; window.tries = 0;
        HTMLMediaElement.prototype.play = function () { window.tries++; return window.hold ? Promise.reject(new DOMException('no', 'NotAllowedError')) : real.call(this) }""")
    page.goto(base + "/stage", wait_until="networkidle")
    page.keyboard.press("2")
    page.locator(".pres", has_text="No sound. Press S to hear her.").wait_for(timeout=3000)
    page.evaluate("window.hold = false")
    page.keyboard.press("s")
    page.wait_for_function("!document.querySelector('[data-voice]').paused && !document.querySelector('[data-voice]').muted", timeout=3000)
    page.wait_for_function("!document.querySelector('.pres').textContent", timeout=3000)
    page.close()


def test_the_sound_is_opened_inside_the_key_press(base, browser):  # noqa: F811
    """play() must be called while the key is being handled, or Safari holds her voice back 7.5 seconds later."""
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.add_init_script("""const real = HTMLMediaElement.prototype.play; window.inKey = 0;
        addEventListener('keydown', () => { window.now = true }, true); addEventListener('keydown', () => { window.now = false });
        HTMLMediaElement.prototype.play = function () { if (window.now) window.inKey++; return real.call(this) }""")
    page.goto(base + "/stage", wait_until="networkidle")
    page.keyboard.press("Space")
    assert page.evaluate("window.inKey") == 1
    assert page.evaluate("[document.querySelector('[data-voice]').paused, document.querySelector('[data-voice]').muted]") == [True, False]
    page.close()
