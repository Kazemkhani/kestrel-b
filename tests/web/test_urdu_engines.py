"""Urdu names and prices, as WebKit (iPhone) and Firefox draw them.

Our Rubik file has no Urdu letters such as ٹ ڈ ے ہ. Chrome kept the word whole; WebKit and Firefox changed face in the
middle of it and its letters came apart. The proof: every Urdu word on the page is drawn exactly as the one face that has
all the letters draws it. Needs the two browsers: uv run playwright install webkit firefox. Where one is missing the
test is skipped and says so.
"""

import os

import pytest
from playwright.sync_api import Error, sync_playwright

from tests.web.test_shop_pages import ROOT, base  # noqa: F401 - the local server

PAGES = {
    "/s/000?lang=ur&i=khalas-dates:2": ".maker h1, .p-n span, .p-u, .price, .bar-go, [data-sum], .deliver p",
    "/o/000?i=khalas-dates:2,date-syrup:1&lang=ur": ".o-head h1, .o-lines span, .o-lines > li > bdi, .o-sum span, .o-sum bdi, .btn",
    "/twin": ".sp-shop[lang=ur] b, .sp-shop[lang=ur] span, .sp-shop[lang=ur] h3, .sp-shop[lang=ur] p",
}
# Draw each Urdu word three times in the page's own size and weight: in the page's font, in the one Urdu face, and in the
# old mixture. Word by word, because a space may come from another face and breaks nothing.
WIDTHS = """(css) => [...document.querySelectorAll(css)].flatMap(e => {
    const s = getComputedStyle(e), box = document.createElement('span');
    box.style.cssText = `position:absolute;white-space:nowrap;font-size:${s.fontSize};font-weight:${s.fontWeight};letter-spacing:0`;
    document.body.append(box);
    const width = (family, word) => { box.textContent = word; box.style.fontFamily = family; return box.getBoundingClientRect().width; };
    const out = e.textContent.split(/[^\\u0600-\\u06ff]+/).filter(Boolean).map(word => ({word, page: width(s.fontFamily, word),
        whole: width('"Noto Sans Arabic"', word), broken: width('"Rubik", "Noto Sans", "Noto Sans Arabic"', word)}));
    box.remove(); return out; })"""


@pytest.fixture(params=["webkit", "firefox"])
def engine(request):
    with sync_playwright() as p:
        try:
            browser = getattr(p, request.param).launch(headless=True)
        except Error as exc:
            if "Executable doesn't exist" in str(exc) or "missing dependencies" in str(exc):
                pytest.skip(f"{request.param} is not installed here")
            raise
        yield browser
        browser.close()


@pytest.mark.parametrize("path", PAGES)
def test_urdu_words_are_drawn_whole(engine, base, path):  # noqa: F811
    page = engine.new_context(viewport={"width": 390, "height": 844}).new_page()
    page.goto(base + path, wait_until="networkidle")
    page.evaluate("""() => Promise.all(['400','600','700'].flatMap(w => ['Rubik','Noto Sans Arabic'].map(f =>
        document.fonts.load(`${w} 20px "${f}"`, 'درہم ٹ'))))""")
    if os.environ.get("SILAH_ENGINE_SHOTS"):
        out = ROOT / "var" / "engines"
        out.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(out / f"{engine.browser_type.name}-{list(PAGES).index(path)}.png"))
    drawn = page.evaluate(WIDTHS, PAGES[path])
    assert len(drawn) >= 4
    assert [d for d in drawn if abs(d["page"] - d["whole"]) > 0.6] == []
    assert any(abs(d["broken"] - d["whole"]) > 0.6 for d in drawn)  # so this check can see the old fault
