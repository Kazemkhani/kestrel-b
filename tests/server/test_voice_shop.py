"""The shop page for a voice-made entry: seven languages, right to left for Arabic
and Urdu, her voice clip, the listen button, null prices, and the live catalogue
rule (nothing reaches a page before approval; only named media are served)."""

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from onboard import pipeline
from server import catalogue, ratelimit, registry, shop
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
LANGS = ["ar", "en", "hi", "ur", "ml", "ru", "zh"]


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


def standin():
    return catalogue.standin_seller()


@pytest.mark.parametrize("lang", LANGS)
def test_the_stand_in_shop_renders_in_each_language(client, lang):
    r = client.get(f"/s/000?lang={lang}")
    assert r.status_code == 200
    assert f'<html lang="{lang}" dir="{"rtl" if lang in ("ar", "ur") else "ltr"}">' in r.text
    seller = standin()
    assert shop.esc(seller["stall_name"][lang]) in r.text
    for words in shop.voice_facts(seller)["said"][lang]:  # her note, written out (WCAG 1.2.1)
        assert shop.esc(words) in r.text
    for product in seller["products"]:
        assert shop.esc(product["names"][lang]) in r.text
    assert shop.esc(shop.strings(lang)["price_not_stated"]) in r.text  # the luqaimat
    assert "35 " in r.text and "20 " in r.text
    for code in LANGS:  # the switch offers all seven
        assert f'href="/s/000?lang={code}"' in r.text


def test_the_threads_loudness_and_phrases_belong_to_the_recording_on_the_page():
    """voice.json was measured from one file: a new recording without new measurements must fail here."""
    facts = shop.voice_facts(standin())
    audio = (ROOT / "web" / "shop" / "standin" / "S-00" / facts["audio"]).read_bytes()
    assert hashlib.sha256(audio).hexdigest() == facts["audio_sha256"]
    ids = {p["product_id"] for p in standin()["products"]}
    assert {p for _, _, p in facts["phrases"] if p} == ids
    assert all(len(facts["said"][lang]) == len(facts["phrases"]) for lang in LANGS)
    assert facts["said"]["ar"][3].endswith("بخمسة وثلاثين درهم.") and facts["phrases"][3][2] == "khalas-dates"


def test_a_real_sellers_note_has_no_invented_loudness_or_moving_words():
    seller = dict(standin(), seller_code="S-91", voice_playable=True, voice_note="m/S-91/voice.mp3")
    html = shop.render_shop(seller, "091", "en", False)
    assert 'data-test="voice-audio"' in html and "data-len" not in html and '"segs":[]' in html
    assert "umm-hamad" not in html and "Sample shop" not in html and 'data-test="transcript"' not in html
    assert 'data-test="description"' in html  # so what she sells is said in words


def test_a_shop_made_on_the_phone_shows_the_arabic_name_she_approved_in_place_of_a_photograph():
    """Never her raw words: `quotes` is still in this entry, as in one published before 23 Dec 2026, and is not shown."""
    seller = dict(standin(), seller_code="S-91", voice_playable=False, order_via="silah_call",
                  products=[{k: v for k, v in p.items() if k != "photo"} for p in standin()["products"]])
    html = shop.render_shop(seller, "091", "en", False)
    assert html.count("said-tile") == 4 and ">تمر خلاص</span>" in html and "بخمسة وثلاثين درهم" not in html and 'data-test="voice"' not in html
    assert '"one":true' in html and "Sample shop" not in html


def test_a_sellers_words_cannot_leave_the_script_tag():
    seller = dict(standin(), products=[dict(standin()["products"][0], product_id="</script><b>")])
    html = shop.render_shop(seller, "091", "en", False)
    assert "</script><b>" not in html


@pytest.mark.parametrize("lang", ["en", "hi", "ur", "ml", "ru", "zh"])
def test_every_language_shows_her_shop_with_no_notes(client, lang):
    r = client.get(f"/s/000?lang={lang}")
    assert 'data-test="mt-note"' not in r.text
    assert shop.esc(shop.pick(standin()["stall_name"], lang)) in r.text


def test_the_voice_clip_is_her_original_audio(client):
    r = client.get("/s/000?lang=en")
    assert 'src="/shop/standin/S-00/voice.mp3"' in r.text
    assert "Hear her voice note (sample, machine voice)" in r.text and "In her own voice" not in r.text
    clip = client.get("/shop/standin/S-00/voice.mp3")
    assert clip.status_code == 200
    assert clip.content == (ROOT / "fixtures" / "inputs" / "voice" / "S-00" / "voice-note.mp3").read_bytes()


@pytest.mark.parametrize("lang", LANGS)
def test_the_sample_note_is_called_a_machine_voice_and_a_real_one_her_own(client, lang):
    """The sample shop's voice note is a library voice (scripts/standin_voice.py), so it never says "her own voice"."""
    words = shop.strings(lang)
    assert words["voice_heading_sample"] != words["voice_heading"]
    page = client.get(f"/s/000?lang={lang}").text
    assert shop.esc(words["voice_heading_sample"]) in page and shop.esc(words["sample"]) in page
    assert f">{shop.esc(words['voice_heading'])}<" not in page
    real = shop.voice_html(dict(standin(), voice_playable=True, voice_note="m/S-01/voice.mp3"), lang, standin=False)
    assert shop.esc(words["voice_heading"]) in real


@pytest.mark.parametrize("lang", LANGS)
def test_the_listen_audio_matches_the_words_on_the_page(client, lang):
    folder, manifest = shop.listen_manifest(standin())
    entry = manifest["languages"][lang]
    text = shop.listen_text(standin(), lang)
    assert entry["text_sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest(), "listen audio is stale: run scripts/listen_audio.py"
    r = client.get(f"/s/000?lang={lang}")
    assert f'data-src="/{folder}/{entry["file"]}"' in r.text
    assert shop.esc(shop.strings(lang)["listen_button"]) in r.text
    assert client.get(f"/{folder}/{entry['file']}").status_code == 200


def test_stale_listen_audio_is_never_offered(client, monkeypatch):
    monkeypatch.setattr(shop, "listen_text", lambda seller, lang: "words the audio does not say")
    r = client.get("/s/000?lang=en")
    assert 'data-test="listen-button"' not in r.text


def test_the_page_never_calls_a_provider_and_holds_no_key(client):
    for lang in LANGS:
        text = client.get(f"/s/000?lang={lang}").text
        assert "elevenlabs.io" not in text and "googleapis" not in text and "xi-api-key" not in text


def test_a_product_without_a_unit_orders_cleanly(client):
    r = client.get("/o/000?p=luqaimat&lang=ar")
    assert r.status_code == 200
    assert "اللقيمات" in r.text
    assert "، ." not in r.text and ", ." not in r.text


# The live catalogue rule, end to end on a laptop (OFFLINE=1, private/ in a temporary folder).


@pytest.fixture()
def live(tmp_path, monkeypatch, client):
    monkeypatch.setattr(catalogue, "PRIVATE", tmp_path / "private")
    reg = tmp_path / "registry.json"
    reg.write_text(
        json.dumps({"stickers": {"014": "S-01"}, "sellers": {"S-01": {"whatsapp": "971000000000", "token": "x" * 32, "status": "open"}}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("SILAH_REGISTRY_PATH", str(reg))
    registry.clear_cache()
    record = json.loads((ROOT / "fixtures" / "inputs" / "voice" / "S-00" / "model-record.json").read_text(encoding="utf-8"))
    from onboard import providers

    d = ROOT / "fixtures" / "inputs" / "voice" / "S-00"
    draft = pipeline.make_draft(
        seller_code="S-01",
        audio_path=d / "voice-note.mp3",
        photo_paths=[d / "photo-1.jpg"],
        models=providers.Replay(record),
        market={"name_en": "Test market", "name_ar": "سوق", "town": "none"},
        stall_kind="dates",
        date="2026-12-12",
        work_dir=tmp_path / "work",
        voice_playable=False,
        stall_name={"ar": "تمور أم حمد، ليوا"},
    )
    return draft, tmp_path


def test_a_draft_is_never_on_a_page(client, live):
    draft, tmp = live
    pipeline.save_draft(draft, tmp / "work")
    r = client.get("/s/014?lang=en")
    assert r.status_code == 503  # no live entry yet: the apology, never the draft
    assert "Khalas" not in r.text


def test_after_approval_the_page_shows_her_entry_and_only_named_media(client, live):
    draft, tmp = live
    pipeline.publish(draft, approve=True, sha=draft["read_back_sha256"], private_dir=tmp / "private", work_dir=tmp / "work")
    r = client.get("/s/014?lang=ru")
    assert r.status_code == 200
    assert '<bdi>35</bdi> <small>дирхамов</small>' in r.text
    assert 'data-test="voice"' not in r.text  # she did not agree that visitors may hear her
    assert 'data-test="listen-button"' not in r.text  # no live calls: listen audio exists for the stand-in only
    assert draft["transcript_ar"] not in r.text
    assert client.get("/m/S-01/p1.jpg").status_code == 200
    assert client.get("/m/S-01/voice.mp3").status_code == 404
    assert client.get("/m/S-01/p2.jpg").status_code == 404
    assert client.get("/m/S-01/draft.json").status_code == 404
    assert client.get("/m/S-02/p1.jpg").status_code == 404


def test_a_price_she_did_not_say_carries_no_estimate_line():
    product = next(p for p in standin()["products"] if p["price"]["value"] is None)
    html = shop.price_html(product["price"], "en")
    assert "Ask for the price" in html
    assert "estimate:" not in html


def test_media_of_a_seller_closed_in_the_registry_are_not_served(client, live):
    draft, tmp = live
    pipeline.publish(draft, approve=True, sha=draft["read_back_sha256"], private_dir=tmp / "private", work_dir=tmp / "work")
    assert client.get("/m/S-01/p1.jpg").status_code == 200
    reg = json.loads(Path(registry.os.environ["SILAH_REGISTRY_PATH"]).read_text(encoding="utf-8"))
    reg["sellers"]["S-01"]["status"] = "closed"
    Path(registry.os.environ["SILAH_REGISTRY_PATH"]).write_text(json.dumps(reg), encoding="utf-8")
    registry.clear_cache()
    assert client.get("/m/S-01/p1.jpg").status_code == 404
    assert client.get("/s/014").text.count("closed") >= 1


def test_media_fail_closed_when_the_registry_is_unavailable(client, live, monkeypatch):
    draft, tmp = live
    pipeline.publish(draft, approve=True, sha=draft["read_back_sha256"], private_dir=tmp / "private", work_dir=tmp / "work")

    def unavailable(code):
        raise registry.RegistryUnavailable("test")

    monkeypatch.setattr(registry, "status_for", unavailable)
    assert client.get("/m/S-01/p1.jpg").status_code == 404


def test_media_have_a_short_private_cache_lifetime(client, live):
    draft, tmp = live
    pipeline.publish(draft, approve=True, sha=draft["read_back_sha256"], private_dir=tmp / "private", work_dir=tmp / "work")
    r = client.get("/m/S-01/p1.jpg")
    assert r.headers["cache-control"] == "private, max-age=300"
