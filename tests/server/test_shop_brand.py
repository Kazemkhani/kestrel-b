"""The brand pass on the shop pages: the mark, prices shown plainly (no notes), and fonts served from this
site only."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import catalogue, ratelimit, registry, shop
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
LANGS = ["ar", "en", "hi", "ur", "ml", "ru", "zh"]
MT_EN = "Machine translated, not yet checked by a native speaker"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    ratelimit.reset()
    yield TestClient(app)
    registry.clear_cache()
    ratelimit.reset()


@pytest.mark.parametrize("lang", LANGS)
def test_the_shop_shows_prices_plainly_with_no_notes(client, lang):
    """16 Dec 2026, owner's decision: no notes panel, no provenance fold and no machine-translation note on the
    shop; the one honesty line is the footer. Each price sits in its own product's row."""
    r = client.get(f"/s/000?lang={lang}")
    products = catalogue.standin_seller()["products"]
    assert MT_EN not in r.text
    assert r.text.count("<details") == 2  # the language control and her words written out
    assert 'data-test="about"' not in r.text
    assert r.text.count('data-test="price"') == len(products)
    rows = re.findall(r'<li class="p" .*?</li>', r.text, re.S)
    assert len(rows) == len(products) and all(row.count('data-test="price"') == 1 for row in rows)
    assert "/ship-quote" not in r.text and 'type="radio"' not in r.text


@pytest.mark.parametrize("path", ["/s/000?lang=en", "/s/000?lang=ar", "/o/000?lang=en", "/s/999"])
def test_the_mark_heads_every_page(client, path):
    r = client.get(path)
    assert r.text.count('data-test="mark"') == 1
    assert "صِلة" in r.text and "SILAH" in r.text


def test_the_language_switch_marks_only_the_current_language(client):
    r = client.get("/s/000?lang=ur")
    current = re.findall(r'<a [^>]*aria-current="page"[^>]*>', r.text)
    assert len(current) == 1 and 'lang="ur"' in current[0]
    control = re.search(r'<details class="lang".*?</details>', r.text, re.S).group(0)
    assert re.findall(r'<a [^>]*data-lang="(\w+)"', control) == LANGS and current[0] in control
    assert "<summary>" in control  # opens without JavaScript


def test_fonts_come_from_this_site_with_their_licence():
    """Fonts and pictures named in the styles (shop.css and the brand tokens) are files on this site; every
    font has its licence beside it; nothing is imported from another address."""
    for name in ("shop/shop.css", "shop/base.css", "shop/brand/brand.css"):
        css = (ROOT / "web" / name).read_text(encoding="utf-8")
        urls = re.findall(r"url\(([^)]*)\)", css)
        assert urls, f"{name} names its files"
        for url in urls:
            path = url.strip("\"'")
            assert path.startswith(("/shop/fonts/", "/shop/art/")), path
            assert (ROOT / "web" / path.lstrip("/")).is_file(), path
        assert "googleapis" not in css and "@import" not in css
    for licence in ("OFL-noto-sans.txt", "OFL-noto-sans-arabic.txt", "OFL-rubik.txt"):
        assert "SIL Open Font License" in (ROOT / "web" / "shop" / "fonts" / licence).read_text(encoding="utf-8")


def test_urdu_is_set_in_one_face_that_has_all_its_letters():
    """Rubik has no letters such as ٹ ڈ ے ہ: WebKit and Firefox then changed face inside a word and it came apart.
    tests/web/test_urdu_engines.py looks at the drawn words in both."""
    for name in ("shop/base.css", "shop/brand/brand.css"):
        css = (ROOT / "web" / name).read_text(encoding="utf-8")
        rule = re.search(r'\n\[lang="?ur"?\]\s*\{([^}]*)\}', css).group(1)
        assert re.search(r'font-family:\s*"Noto Sans Arabic"', rule), name
    for token in ("--f", "--font-display", "--font-body"):  # every way a page asks for its face
        face = re.search(r'\nhtml\[lang="ur"\],\n\[lang="ur"\][^}]*' + token + r':\s*([^;]*);', css).group(1)
        assert face.startswith('"Noto Sans Arabic"'), token
