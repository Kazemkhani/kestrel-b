"""The design pass in a real browser (docs/DESIGN.md): every page at 390 x 844 and 1440 x 900.

Each page must fit the screen without sideways scroll, keep its controls at least 44 px tall, give every picture
its size and alt text, stay under 600 KB on the wire and keep its honesty lines. Screenshots go to
var/screens/design/ for a person to look at. On macOS, where the references in tests/web/screens/ were made,
each screenshot is also compared with its reference; SILAH_UPDATE_SCREENS=1 writes new references after a
deliberate design change. Other systems draw fonts a little differently, so there the comparison is skipped and
the layout checks still run.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from scripts.browser import launch

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "var" / "screens" / "design"
REFERENCE = Path(__file__).resolve().parent / "screens"
SIZES = {"phone": (390, 844), "desk": (1440, 900)}
BUDGET = 600 * 1024
PAGES = {
    "home": ("/", "Silah connects buyer and seller"),
    "home-ar": ("/?lang=ar", "صِلة تصل الزبون بالبائعة"),
    "twin": ("/twin", "See it from both sides."),
    "twin-ar": ("/twin?lang=ar", "شاهدها من الجهتين."),
    "sellers": ("/sellers", "Your stall, on every box."),
    "sellers-ar": ("/sellers?lang=ar", "بسطتك، على كل علبة."),
    "ship": ("/ship-quote?town=liwa&city=dubai&kg=2&go=1", "Silah does not book, carry or take payment for parcels."),
    "ship-ar": ("/ship-quote?town=ghayathi&city=riyadh&kg=2&lang=ar&go=1", "صِلة لا تحجز الطرود"),
    "shop-en": ("/s/000?lang=en", "Hear this shop in your language"),
    "shop-ar": ("/s/000?lang=ar", "متجر نموذجي، صُنع لهاكاثون تطوير."),
    "order-en": ("/o/000?p=khalas-dates&lang=en", "Your order is ready to send."),
    "order-ar": ("/o/000?p=khalas-dates&lang=ar", "طلبك جاهز للإرسال."),
}
# The order page makes a fresh order code on every tap, or none once a visitor is over the tap limit, so its
# text and height change by design: its layout rules are checked, its picture is not compared.
VARIES = {"order-en", "order-ar"}
# Controls a thumb has to hit. Links inside running text are exempt, as in any document.
CONTROLS = "button, summary, .langs a, .lang a, .back, .button, .btn, .link, .bar-link, .quiet-link, .tongues a, .fn"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base():
    port = free_port()
    env = dict(os.environ, OFFLINE="1", SILAH_SITE="web", SILAH_SHIP_QUOTE="1",  # off on the site
               SILAH_VISITOR_KEY="a key used only by these tests")  # so an order keeps its code when the page is opened again
    env.pop("SILAH_REGISTRY_PATH", None)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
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


def compare(shot: Path, name: str) -> str | None:
    """None when the screenshot matches its reference (or no comparison applies here), else what differs."""
    ref = REFERENCE / name
    small = Image.open(shot).convert("RGB")
    small = small.resize((small.width // 2, small.height // 2))
    if os.environ.get("SILAH_UPDATE_SCREENS") == "1":
        REFERENCE.mkdir(exist_ok=True)
        small.save(ref, optimize=True)
        return None
    if sys.platform != "darwin" or not ref.is_file():
        return None
    want = Image.open(ref).convert("RGB")
    if abs(want.height - small.height) > 4 or want.width != small.width:
        return f"{name}: size {small.size} against reference {want.size}"
    h = min(want.height, small.height)
    diff = ImageChops.difference(want.crop((0, 0, want.width, h)), small.crop((0, 0, small.width, h))).convert("L")
    changed = sum(diff.point(lambda v: 255 if v > 48 else 0).histogram()[255:]) / (want.width * h)
    return f"{name}: {changed:.1%} of the page changed" if changed > 0.02 else None


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_page_meets_the_design_rules(base, browser, name, size):
    path, must_say = PAGES[name]
    width, height = SIZES[size]
    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce",
                              is_mobile=size == "phone", has_touch=size == "phone", locale="en-GB")
    page = ctx.new_page()
    done, errors = [], []
    page.on("requestfinished", lambda r: done.append(r))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(base + path, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    # scroll through once, as a visitor would, so the lazy pictures below the first screen load
    page.evaluate("""async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) {
        window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); }""")
    page.add_style_tag(content=".order-bar { position: static !important; }")  # one tall picture has no bottom
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)

    assert errors == [], errors
    assert must_say in page.content()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "sideways scroll"

    small = page.evaluate(f"""() => [...document.querySelectorAll({CONTROLS!r})]
        .filter(e => e.offsetParent !== null)
        .map(e => [e.id || e.className || e.tagName, e.getBoundingClientRect().height])
        .filter(([, h]) => h < 44)""")
    assert small == [], f"controls under 44 px: {small}"

    pictures = page.evaluate("""() => [...document.images].map(i => ({src: i.getAttribute('src'),
        w: i.getAttribute('width'), h: i.getAttribute('height'), alt: i.getAttribute('alt')}))""")
    for p in pictures:
        assert p["w"] and p["h"] and p["alt"] is not None, p
        seller_photo = p["src"].startswith(("/shop/standin/", "/m/"))  # the seller's own photos, as approved
        assert seller_photo or p["src"].endswith((".svg", ".webp")), f"pictures are SVG or WebP: {p['src']}"

    wire = sum(r.sizes()["responseBodySize"] + r.sizes()["responseHeadersSize"] for r in done
               )
    assert wire < BUDGET, f"{name}: {wire // 1024} KB on the wire"

    SHOTS.mkdir(parents=True, exist_ok=True)
    shot = SHOTS / f"{name}-{size}.png"
    page.screenshot(path=str(shot), full_page=True)
    ctx.close()
    problem = None if name in VARIES else compare(shot, f"{name}-{size}.png")
    assert problem is None, problem


PLAYS = {"phone": (390, 844), "small": (360, 640), "desk": (1440, 900)}


@pytest.mark.parametrize("lang", ["en", "ar"])
@pytest.mark.parametrize("size", PLAYS)
def test_her_shop_builds_itself_while_she_speaks_and_ends_at_her_shop(base, browser, size, lang):
    """One press: her words appear, prices drop onto their tags, she says yes, and the shop that opened has a button
    to the real sample shop, on a phone and on a laptop. "Rehearsal" stays on the picture from first to last."""
    width, height = PLAYS[size]
    ctx = browser.new_context(viewport={"width": width, "height": height}, is_mobile=size != "desk", has_touch=size != "desk",
                              locale="en-GB")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + f"/?lang={lang}", wait_until="networkidle")
    live = page.locator("[data-live]")
    assert live.is_hidden()
    page.locator("[data-hear]").click()
    page.wait_for_function("document.querySelector('[data-voice]').currentTime > 5")
    assert page.locator("[data-live] .phrase .on").count() > 0  # her words, as she says them
    assert "35" not in page.locator("[data-live] .tag").first.inner_text()  # no price before she has said it
    assert live.get_by_text("Rehearsal. Sample seller, machine voice.").is_visible()
    page.wait_for_function("document.querySelector('[data-voice]').currentTime > 9.5")
    assert "35" in page.locator("[data-live] .tag").first.inner_text()
    page.evaluate("document.querySelector('[data-voice]').currentTime = 22")
    page.locator("[data-live].is-open").wait_for(timeout=30_000)
    page.wait_for_timeout(700)
    assert live.get_by_text("Rehearsal. Sample seller, machine voice.").is_visible()
    go = page.locator("[data-live] .go")
    assert go.is_visible() and go.inner_text().strip() == {"en": "See her shop", "ar": "شاهد متجرها"}[lang]
    box = go.bounding_box()
    assert box["height"] >= 44 and box["y"] + box["height"] <= height
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    go.click()
    page.wait_for_url(f"**/s/000?lang={lang}")
    assert errors == []
    ctx.close()


@pytest.mark.parametrize("size", [(360, 640), (390, 844), (768, 1024), (1440, 900)])
def test_her_words_on_the_home_page_have_a_small_english_caption(base, browser, size):
    """The English page only: the Arabic page already shows the words she says."""
    page = browser.new_page(viewport={"width": size[0], "height": size[1]}, locale="en-GB")
    page.goto(base + "/?lang=en", wait_until="networkidle")
    page.locator("[data-hear]").click()
    page.wait_for_function("() => { const c = document.querySelector('[data-live] .cap'); return c && c.textContent === DATA.caps[3][1] }", timeout=15_000)
    hidden = page.evaluate("""() => { const c = document.querySelector('[data-live] .cap'), own = c.textContent, out = [];
        for (const [, words] of DATA.caps) { c.textContent = words; const r = document.createRange(); r.selectNodeContents(c);
            for (const b of r.getClientRects()) for (const e of document.querySelectorAll('[data-live] .tag, [data-live] .note, [data-live] .clock, [data-live] .sil, [data-live] .phrase, .h-x')) {
                const o = e.getBoundingClientRect(); if (o.width && b.left < o.right && o.left < b.right && b.top < o.bottom - 1 && o.top < b.bottom - 1) out.push([words, e.className]) } }
        c.textContent = own; return out }""")
    assert hidden == []
    page.evaluate("document.querySelector('[data-voice]').currentTime = 23")
    page.locator("[data-live].is-back").wait_for(timeout=10_000)
    assert page.locator("[data-live] .cap").count() == 0  # it goes when she has finished
    page.goto(base + "/?lang=ar", wait_until="networkidle")
    assert page.evaluate("DATA.caps") == []
    page.close()


def test_a_voice_note_that_cannot_load_gives_the_button_back(base, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB")
    page = ctx.new_page()
    page.route("**/voice.mp3", lambda r: r.abort())
    page.goto(base + "/", wait_until="load")
    page.locator("[data-hear]").click()
    page.wait_for_timeout(1500)
    assert page.locator("[data-live]").is_hidden() and page.locator("[data-hear]").is_visible()
    ctx.close()


@pytest.mark.parametrize("lang", ["en", "ar"])
@pytest.mark.parametrize("size", [(360, 640), (390, 844), (1440, 900)])
def test_the_one_button_is_on_the_first_screen(base, browser, size, lang):
    ctx = browser.new_context(viewport={"width": size[0], "height": size[1]}, reduced_motion="reduce", locale="en-GB")
    page = ctx.new_page()
    page.goto(base + f"/?lang={lang}", wait_until="networkidle")
    for name in ("home-hear", "home-note"):  # and what it is, beside it
        box = page.locator(f"[data-test={name}]").bounding_box()
        assert box["y"] + box["height"] <= size[1], name
    ctx.close()


@pytest.mark.parametrize("lang", ["en", "ar"])
@pytest.mark.parametrize("width", [195, 320, 390, 1024, 1440, 1920])
def test_the_home_page_fits_every_width_and_the_cord_never_crosses_her_words(base, browser, width, lang):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion="reduce", locale="en-GB")
    page = ctx.new_page()
    page.goto(base + f"/?lang={lang}", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(200)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "sideways scroll"
    crossed = page.evaluate("""() => {
        const tie = document.querySelector('[data-tie]'), t = tie.getBoundingClientRect(), path = tie.querySelector('.cord path');
        const boxes = [...tie.querySelectorAll('.says, .says b, h2, .flag, .price-line bdi')].flatMap(e => {
            const r = document.createRange(); r.selectNodeContents(e); return [...r.getClientRects()]});
        const n = path.getTotalLength(), hits = [];
        for (let i = 12; i <= n - 2; i += 3) { const p = path.getPointAtLength(i), x = p.x + t.left, y = p.y + t.top;
            if (boxes.some(b => x > b.left + 2 && x < b.right - 2 && y > b.top + b.height * .25 && y < b.bottom - b.height * .25)) hits.push([x | 0, y | 0]); }
        return hits }""")
    assert crossed == [], crossed[:5]
    ctx.close()


def test_the_home_page_still_works_without_a_script(base, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, java_script_enabled=False, locale="en-GB")
    page = ctx.new_page()
    page.goto(base + "/", wait_until="load")
    assert page.locator("[data-hear]").is_hidden() and page.locator("noscript audio, .h-w audio[controls]").first.is_visible()
    page.locator(".lang summary").click()
    page.locator(".lang a[lang=ar]").click()
    assert page.url.endswith("/?lang=ar")
    page.locator(".tongues a[lang=ml]").click()
    assert page.url.endswith("/s/000?lang=ml")
    ctx.close()


def test_the_order_button_stays_in_reach_while_the_products_are_in_view(base, browser):
    """On a phone the order button sits at the bottom of the screen as soon as the product list is in view."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-GB")
    page = ctx.new_page()
    page.goto(base + "/s/000?lang=en", wait_until="networkidle")
    assert not page.locator("[data-test=order-button]").is_visible()  # nothing chosen yet
    page.locator(".plus").first.click()
    page.wait_for_timeout(500)  # the bar has risen
    box = page.locator("[data-test=order-button]").bounding_box()
    assert box["y"] + box["height"] <= 844 and box["height"] >= 56
    ctx.close()


@pytest.mark.parametrize("lang", ["en", "ar", "hi", "ur", "ml", "ru", "zh"])
def test_everything_she_sells_and_the_send_button_are_on_the_first_screen_of_a_small_phone(base, browser, lang):
    ctx = browser.new_context(viewport={"width": 360, "height": 640}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(f"{base}/s/000?lang={lang}", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    pluses = [p.bounding_box() for p in page.locator(".plus").all()]
    assert len(pluses) == 4 and pluses[3]["y"] + pluses[3]["height"] <= 640
    page.goto(f"{base}/o/000?i=khalas-dates:2,date-syrup:1&lang={lang}", wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    send = page.locator("[data-test=open-whatsapp]").bounding_box()
    assert send["y"] + send["height"] <= 640 and send["height"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    ctx.close()
