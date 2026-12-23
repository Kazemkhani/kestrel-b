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
CONTROLS = "button, summary, .langs a, .lang a, .back, .button, .btn, .link, .bar-link, .quiet-link"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base():
    port = free_port()
    env = dict(os.environ, OFFLINE="1", SILAH_SITE="web", SILAH_SHIP_QUOTE="1")  # off on the site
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


def test_the_story_plays_with_motion_and_keeps_her_shop_in_reach(base, browser):
    """With motion on, a phone: the mark ties itself, the pain beats change as you scroll, the car moves frame
    by frame, the thumb's button appears after the first screen and the page never scrolls sideways."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="en-GB")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/", wait_until="load")
    page.wait_for_timeout(1500)
    assert page.evaluate("document.documentElement.classList.contains('motion')")
    page.wait_for_timeout(2600)
    assert page.locator("[data-dock]").get_attribute("class") == "dock"
    top = page.evaluate("document.querySelector('.pain').getBoundingClientRect().top + scrollY")
    run = page.evaluate("document.querySelector('.pain').offsetHeight - innerHeight")
    seen = []
    for f in (0.1, 0.5, 0.9):
        page.evaluate(f"window.scrollTo(0, {top + f * run})")
        page.wait_for_timeout(500)
        seen.append(page.evaluate("[...document.querySelectorAll('.pain .panel')].findIndex(p => p.classList.contains('on'))"))
    assert seen == [0, 1, 2]
    page.evaluate(f"window.scrollTo(0, {top + 0.5 * run})")
    page.wait_for_timeout(300)
    assert page.evaluate("getComputedStyle(document.querySelector('.car-frames')).getPropertyValue('--car')") != ""
    assert "show" in page.locator("[data-dock]").get_attribute("class")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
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
