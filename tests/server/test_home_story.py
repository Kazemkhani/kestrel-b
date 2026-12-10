"""The story pages (/ and /sellers) and the shared brand: what each screen must say and link to, in English
and Arabic; the honesty notes gathered in one panel; numbers with their sources; the AI named where it is;
and the delivery rules (gzip for text, a day's cache for fonts and pictures)."""

import gzip
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import home, registry
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
BAND = "STAND-IN DATA, NOT A RESULT"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("SILAH_VISITOR_KEY", "a key used only by these tests")
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(ROOT / "tests" / "fixtures" / "registry.test.json"))
    registry.clear_cache()
    yield TestClient(app)
    registry.clear_cache()


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_story_has_its_six_chapters_in_order(client, lang):
    r = client.get(f"/?lang={lang}")
    assert r.status_code == 200
    order = [r.text.index(f'data-test="ch-{name}"') for name in ("hero", "pain", "how", "ai", "why", "end")]
    assert order == sorted(order)
    assert f'<html lang="{lang}" dir="{"rtl" if lang == "ar" else "ltr"}">' in r.text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_one_call_to_action_the_demo_shop_and_sellers_second(client, lang):
    text = re.sub(r"\s+", " ", client.get(f"/?lang={lang}").text)
    assert f'href="/s/000?lang={lang}" data-test="home-shop"' in text
    assert f'href="/s/000?lang={lang}" data-test="home-shop-end"' in text
    assert f'href="/sellers?lang={lang}" data-test="home-sellers"' in text
    words = home.words()[lang]
    assert words["cta"] in text and words["cta_sellers"] in text


def test_the_home_page_says_where_the_ai_is_and_that_silah_only_connects(client):
    r = client.get("/")
    assert "AI turns her voice note into a shop in seven languages." in r.text
    assert "Every price is checked against her own words." in r.text
    assert "The AI never writes a number." in r.text
    assert "Silah connects you with the seller. It does not sell, deliver or take payment." in r.text


def test_the_visitor_number_carries_its_source_beside_it_and_in_the_panel(client):
    r = client.get("/")
    sources = home.words()["sources"]
    assert "700,000+" in r.text and "in 23 days" in r.text
    assert r.text.count(f'href="{sources["visitors"]}"') == 2  # beside the number, and in About this prototype
    for key in ("liwa", "dhafra", "dates", "dalma", "yasat"):
        assert f'href="{sources[key]}"' in r.text


@pytest.mark.parametrize("path", ["/", "/?lang=ar", "/sellers", "/sellers?lang=ar"])
def test_the_honesty_notes_sit_in_one_panel_with_the_band(client, path):
    r = client.get(path)
    assert r.text.count('data-test="about"') == 1
    assert BAND in r.text
    assert "Student prototype for the Tatweer Hackathon, Edition 2." in r.text
    lang = "ar" if "ar" in path else "en"
    for line in home.words()[lang]["about"]:
        assert line.replace("'", "&#x27;") in r.text or line in r.text


def test_the_story_shows_the_products_real_output(client):
    """The order message, the seven-language shop and the shipping prices come from the product's own code."""
    r = client.get("/")
    assert "السلام عليكم" in r.text and home.EXAMPLE_CODE in r.text
    assert r.text.count('class="mini-shop') == 7 and r.text.count("data-lang-chip") == 7
    assert "35 AED" in r.text and "35 درهم" in r.text
    for carrier in ("Aramex", "DHL Express", "FedEx", "UPS"):
        assert carrier in r.text
    assert r.text.count("test price, example response, not live") == 4


def test_the_stand_in_voice_quote_is_the_voice_notes_own_words():
    script = json.loads((ROOT / "fixtures/inputs/voice/S-00/script.json").read_text(encoding="utf-8"))["text_ar"]
    assert home.words()["voice_quote_ar"].rstrip(".") in script


def test_home_words_have_the_same_keys_in_english_and_arabic():
    words = home.words()
    assert set(words["en"]) == set(words["ar"])


def test_an_unknown_language_falls_back_to_english(client):
    assert '<html lang="en"' in client.get("/?lang=xx").text


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_sellers_page_has_three_steps_the_terms_and_the_demo_shop(client, lang):
    r = client.get(f"/sellers?lang={lang}")
    assert r.status_code == 200
    steps = re.search(r'data-test="seller-steps">(.*?)</ol>', r.text, re.S).group(1)
    assert steps.count("<li>") == 3
    assert f'href="/s/000?lang={lang}" data-test="sellers-shop"' in re.sub(r"\s+", " ", r.text)
    for term in home.words()[lang]["sellers_terms"]:
        assert term in r.text


@pytest.mark.parametrize("path", ["/", "/sellers", "/s/000?lang=en", "/o/000?p=khalas-dates&lang=en", "/s/999", "/ship-quote"])
def test_every_page_wears_the_same_header_and_brand(client, path):
    r = client.get(path)
    assert r.text.count('data-test="bar"') == 1 and r.text.count('data-test="mark"') == 1
    assert '/shop/brand/brand.css' in r.text and '/shop/shop.css' in r.text
    assert "prefers-reduced-motion" in r.text  # the motion switch respects reduced motion


@pytest.mark.parametrize("path", ["/", "/sellers", "/s/000", "/ship-quote"])
def test_no_page_loads_a_script_or_style_from_another_address(client, path):
    r = client.get(path)
    assert not re.search(r'<(script|link)[^>]+(src|href)="(https?:)?//', r.text)


def web_files():
    """The delivery rules around the files in web/ itself, so a stale dist/ left by an old build cannot hide a
    missing rule (the server prefers dist/site when it exists)."""
    from starlette.applications import Starlette
    from starlette.routing import Mount
    from starlette.staticfiles import StaticFiles

    from server.delivery import Delivery

    return TestClient(Delivery(Starlette(routes=[Mount("/", StaticFiles(directory=ROOT / "web"))])))


def test_text_is_gzipped_and_media_is_not(client):
    r = client.get("/", headers={"accept-encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"
    files = web_files()
    for path in ("/shop/vendor/motion-14.14.0.js", "/shop/shop.css", "/shop/story.js"):
        assert files.get(path, headers={"accept-encoding": "gzip"}).headers.get("content-encoding") == "gzip", path
    for path in ("/shop/fonts/rubik-latin.woff2", "/shop/art/car-leaving-8.webp", "/shop/standin/S-00/voice.mp3"):
        r = files.get(path, headers={"accept-encoding": "gzip"})
        assert r.status_code == 200 and "content-encoding" not in r.headers, path


def test_fonts_and_pictures_are_cached_pages_keep_their_own_rule(client):
    files = web_files()
    assert files.get("/shop/fonts/rubik-arabic.woff2").headers["cache-control"] == "public, max-age=86400"
    assert files.get("/shop/art/festival-night-640.webp").headers["cache-control"] == "public, max-age=86400"
    assert files.get("/shop/shop.css").headers["cache-control"] == "public, max-age=300"
    assert client.get("/s/000").headers["cache-control"] == "no-store"


def test_the_vendored_library_has_its_licence_and_recipe():
    vendor = ROOT / "web" / "shop" / "vendor"
    assert "MIT License" in (vendor / "LICENSE-motion.md").read_text(encoding="utf-8")
    readme = (vendor / "README.md").read_text(encoding="utf-8")
    assert "motion@14.14.0" in readme and "esbuild" in readme
    assert (vendor / "motion-14.14.0.js").read_text(encoding="utf-8").startswith("var Motion=")


def test_the_brand_can_be_swapped_in_one_folder():
    """The mark is one file, and the colours and the display face are tokens in one file beside it."""
    brand = ROOT / "web" / "shop" / "brand"
    svg = (brand / "mark.svg").read_text(encoding="utf-8")
    for part in ("m-date-l", "m-date-r", "m-thread", "m-knot", "m-words"):
        assert part in svg
    tokens = (brand / "brand.css").read_text(encoding="utf-8")
    assert "--accent:" in tokens and "--font-display:" in tokens and "--frame:" in tokens
    shop_css = (ROOT / "web" / "shop" / "shop.css").read_text(encoding="utf-8")
    assert not re.search(r"#486e4e|#3d5f43", shop_css, re.I), "the accent is named only in brand.css"


BRIEF_QUOTE = (
    "We look forward to the stations making the region's destinations more accessible and enabling more visitors to "
    "discover all that Al Dhafra has to offer. In doing so, they will support tourism and economic activity, "
    "strengthen local businesses, and create new business and employment opportunities for the people of the region."
)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_leaders_words_are_a_text_card_verbatim_credited_and_sourced(client, lang):
    """STORY-BRIEF.md: a quote card, text only; never a photograph or a drawn or animated likeness."""
    r = client.get(f"/?lang={lang}")
    card = re.search(r'<figure class="quote-card[^"]*" data-test="leader">(.*?)</figure>', r.text, re.S).group(1)
    assert BRIEF_QUOTE.replace("'", "&#x27;") in card or BRIEF_QUOTE in card
    assert "<img" not in card and "<svg" not in card
    assert 'href="https://www.wam.ae/en/article/c3gt6ne-hamdan-bin-zayed-inaugurates-etihad-rail%E2%80%99s-liwa"' in card
    assert "27" in card and "2026" in card
    if lang == "ar":
        assert "ترجمة عمل من فريق Visionary" in card  # our translation, labelled, never passed off as his Arabic


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_three_programmes_are_served_never_joined(client, lang):
    r = client.get(f"/?lang={lang}")
    block = re.search(r'data-test="goals">(.*?)</div>', r.text, re.S).group(1)
    assert block.count("<li>") == 3
    sources = home.words()["sources"]
    for key in ("maan", "families", "tourism"):
        assert sources[key] in block
    assert "“train and qualify 1,000 entrepreneurs from Emirati families over a period of five years”" in block
    for never in ("part of the", "endorsed", "delivering", "in partnership"):
        assert never not in block.lower().replace("not part of these programmes", "")


def test_the_pain_lines_carry_their_sources(client):
    r = client.get("/")
    sources = home.words()["sources"]
    assert "Al Dhafra&#x27;s hotels hosted 147,900 guests in all of 2025." in r.text or "Al Dhafra's hotels hosted 147,900 guests in all of 2025." in r.text
    assert "Winning a new customer costs five to 25 times more than keeping one." in r.text
    assert f'href="{sources["hotels"]}"' in r.text and f'href="{sources["keep"]}"' in r.text
