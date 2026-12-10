"""The brand pass on the shop pages: the mark, one machine-translation note on the
English page, the price provenance folded behind "Where this price comes from",
and fonts served from this site only."""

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


def test_the_english_page_says_machine_translated_once(client):
    r = client.get("/s/000?lang=en")
    assert r.text.count('data-test="mt-note"') == 1
    assert r.text.count(MT_EN) == 1


@pytest.mark.parametrize("lang", ["ar", "hi", "ur", "ml", "ru", "zh"])
def test_other_languages_keep_the_note_in_english_and_their_own_language(client, lang):
    r = client.get(f"/s/000?lang={lang}")
    assert r.text.count('data-test="mt-note"') == 1
    assert r.text.count(MT_EN) == 1
    assert shop.esc(shop.strings(lang)["mt_note"]) in r.text


@pytest.mark.parametrize("lang", LANGS)
def test_every_price_has_its_provenance_behind_one_closed_disclosure(client, lang):
    r = client.get(f"/s/000?lang={lang}")
    products = catalogue.standin_seller()["products"]
    blocks = re.findall(r'<details class="why" data-test="price-why">(.*?)</details>', r.text, re.S)
    assert len(blocks) == len(products)
    assert "<details open" not in r.text  # folded until the visitor asks
    summary = f"<summary>{shop.esc(shop.strings(lang)['price_why'])}</summary>"
    for product, block in zip(products, blocks):
        assert block.startswith(summary)
        assert 'class="source"' in block
        assert shop.esc(product["price"]["source"]) in block
        estimated = product["price"].get("kind") == "simulated" and product["price"].get("value") is not None
        assert ('class="estimate"' in block) == estimated
    # the price itself stays outside the fold, and the fold sits outside the label
    assert r.text.count('data-test="price"') == len(products)
    for row in re.findall(r'<div class="product">(.*?)</div>', r.text, re.S):
        label = re.search(r"<label .*?</label>", row, re.S).group(0)
        assert "<details" not in label and 'data-test="price"' in label


@pytest.mark.parametrize("path", ["/s/000?lang=en", "/s/000?lang=ar", "/o/000?lang=en", "/s/999"])
def test_the_mark_heads_every_page(client, path):
    r = client.get(path)
    assert r.text.count('data-test="mark"') == 1
    assert "صِلة" in r.text and "SILAH" in r.text


def test_the_language_switch_marks_only_the_current_language(client):
    r = client.get("/s/000?lang=ur")
    current = re.findall(r'<a [^>]*aria-current="page"[^>]*>', r.text)
    assert len(current) == 1 and 'lang="ur"' in current[0]


def test_fonts_come_from_this_site_with_their_licence():
    """Fonts and pictures named in the styles (shop.css and the brand tokens) are files on this site; every
    font has its licence beside it; nothing is imported from another address."""
    for name in ("shop/shop.css", "shop/brand/brand.css"):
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
