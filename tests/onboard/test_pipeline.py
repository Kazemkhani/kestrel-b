"""onboard/pipeline.py with the models replaced by a stub (no network, deterministic).

Every product, unit and price here is invented for the tests. Not a real seller.
"""

import io
import json

import pytest
from PIL import Image

from onboard import pipeline

TRANSCRIPT = (
    "السلام عليكم. عندنا تمر خلاص من المزرعة، العلبة كيلو بخمسة وثلاثين درهم. "
    "وعندنا دبس تمر، القارورة بعشرين درهم. واللقيمات نسويها على الطلب، والسعر نتفق عليه. "
    "الاستلام من الكشك، والتوصيل داخل أبوظبي بالاتفاق."
)


def structured(**overrides):
    out = {
        "stall_name_quote": None,
        "products": [
            {"slug": "khalas-dates", "name_quote": "تمر خلاص", "unit_quote": "العلبة كيلو", "price_quote": "بخمسة وثلاثين درهم"},
            {"slug": "date-syrup", "name_quote": "دبس تمر", "unit_quote": "القارورة", "price_quote": "بعشرين درهم"},
            {"slug": "luqaimat", "name_quote": "اللقيمات", "unit_quote": None, "price_quote": None},
        ],
        "delivery_quote": "الاستلام من الكشك، والتوصيل داخل أبوظبي بالاتفاق",
        "description_ar": "تمر خلاص ودبس تمر من مزرعة العائلة، ولقيمات على الطلب.",
    }
    out.update(overrides)
    return out


def translations(fields):
    """A stand-in translator: '<lang>: <key>' for every field, and the right number where one is due."""
    out = {}
    for lang in pipeline.TARGETS:
        out[lang] = {key: f"{lang} text for {key.split(':')[0]}" for key in fields}
    out["en"]["intro"] = "Peace be upon you. Khalas dates, a one-kilo box for 35 dirhams..."
    return out


class Stub:
    def __init__(self, structure=None, translate=None, transcript=TRANSCRIPT):
        self._structure = structure or structured()
        self._translate = translate or translations
        self._transcript = transcript
        self.calls = []

    def transcribe(self, audio: bytes, mime: str) -> str:
        self.calls.append("transcribe")
        return self._transcript

    def structure(self, transcript: str) -> dict:
        self.calls.append("structure")
        return json.loads(json.dumps(self._structure))

    def translate(self, fields: dict) -> dict:
        self.calls.append("translate")
        return self._translate(fields)


def make(tmp_path, models=None, photos=(), **kw):
    audio = tmp_path / "note.mp3"
    audio.write_bytes(b"ID3 invented audio bytes for a test")
    return pipeline.make_draft(
        seller_code=kw.pop("seller_code", "S-01"),
        audio_path=audio,
        photo_paths=list(photos),
        models=models or Stub(),
        market={"name_en": "Test market", "name_ar": "سوق", "town": "none"},
        stall_kind="dates",
        date="2026-12-12",
        work_dir=tmp_path / "work",
        **kw,
    )


def test_prices_are_read_from_her_words_by_code(tmp_path):
    draft = make(tmp_path)
    prices = [p["price"]["value"] for p in draft["products"]]
    assert prices == [35.0, 20.0, None]
    assert draft["products"][0]["quotes"]["price"] == "بخمسة وثلاثين درهم"


def test_a_price_the_seller_did_not_say_stays_null(tmp_path):
    draft = make(tmp_path)
    luqaimat = draft["products"][2]
    assert luqaimat["price"]["value"] is None
    assert "did not say a price" in luqaimat["price"]["why_missing"]
    assert any("price not heard" in f for f in draft["flags"])


def test_a_number_the_model_offers_is_ignored(tmp_path):
    s = structured()
    s["products"][2]["price"] = 15  # the model invents a price for the luqaimat
    s["products"][2]["price_value"] = 15
    draft = make(tmp_path, models=Stub(structure=s))
    assert draft["products"][2]["price"]["value"] is None
    assert any("model offered a number" in f for f in draft["flags"])


def test_a_price_quote_not_in_the_transcript_gives_no_price(tmp_path):
    s = structured()
    s["products"][1]["price_quote"] = "بخمسة وعشرين درهم"  # not what she said
    draft = make(tmp_path, models=Stub(structure=s))
    assert draft["products"][1]["price"]["value"] is None
    assert draft["products"][1]["quotes"]["price"] is None
    assert any("price not heard" in f for f in draft["flags"])


def test_a_product_whose_name_is_not_in_the_transcript_is_removed(tmp_path):
    s = structured()
    s["products"].append({"slug": "honey", "name_quote": "عسل سدر", "unit_quote": None, "price_quote": "بعشرين درهم"})
    draft = make(tmp_path, models=Stub(structure=s))
    assert [p["product_id"] for p in draft["products"]] == ["khalas-dates", "date-syrup", "luqaimat"]
    assert any("name not heard" in f for f in draft["flags"])


def test_a_unit_not_in_the_transcript_is_left_empty(tmp_path):
    s = structured()
    s["products"][0]["unit_quote"] = "علبة نص كيلو"
    draft = make(tmp_path, models=Stub(structure=s))
    product = draft["products"][0]
    assert product["unit_label"] == {}
    assert "unit_why_missing" in product
    assert product["price"]["value"] == 35.0


def test_a_translation_that_adds_a_number_is_dropped(tmp_path):
    def adds_number(fields):
        out = translations(fields)
        out["en"]["unit:0"] = "1 kg box"  # the Arabic says no digit
        out["ru"]["description"] = "Финики за 40 дирхамов"
        return out

    draft = make(tmp_path, models=Stub(translate=adds_number))
    assert "en" not in draft["products"][0]["unit_label"]
    assert "ru" not in draft["description"]
    assert any("added a number" in f for f in draft["flags"])


def test_a_description_that_adds_a_number_is_dropped(tmp_path):
    draft = make(tmp_path, models=Stub(structure=structured(description_ar="تمر بأربعين درهم")))
    assert draft["description"] == {}
    assert any("description" in f for f in draft["flags"])


def test_every_translation_is_marked_machine_made(tmp_path):
    draft = make(tmp_path)
    assert draft["machine_translated_languages"] == ["en", "hi", "ur", "ml", "ru", "zh"]
    assert draft["languages"] == ["ar", "en", "hi", "ur", "ml", "ru", "zh"]
    assert set(draft["products"][0]["names"]) == {"ar", "en", "hi", "ur", "ml", "ru", "zh"}
    assert draft["products"][0]["names"]["ar"] == "تمر خلاص"


def test_a_phone_number_in_the_voice_note_is_removed_from_the_transcript(tmp_path):
    spoken = "9715" + "01234567"
    draft = make(tmp_path, models=Stub(transcript=TRANSCRIPT + f" رقمي {spoken}"))
    assert spoken not in json.dumps(draft, ensure_ascii=False)
    assert any("phone-shaped number removed" in f for f in draft["flags"])


def test_her_audio_is_kept_unchanged_as_the_voice_clip(tmp_path):
    draft = make(tmp_path, voice_playable=True)
    kept = tmp_path / "work" / "media" / "voice.mp3"
    assert kept.read_bytes() == b"ID3 invented audio bytes for a test"
    assert draft["voice_note_file"] == "voice.mp3"
    assert draft["voice_playable"] is True


def test_photos_are_given_to_products_in_order_and_cleaned(tmp_path):
    paths = []
    for i, colour in enumerate(["red", "green"]):
        im = Image.new("RGB", (3000, 2000), colour)
        exif = Image.Exif()
        exif[0x010F] = "Invented camera maker"
        path = tmp_path / f"p{i}.jpg"
        im.save(path, exif=exif)
        paths.append(path)
    draft = make(tmp_path, photos=paths)
    assert [p["photo_file"] for p in draft["products"]] == ["p1.jpg", "p2.jpg", None]
    out = Image.open(io.BytesIO((tmp_path / "work" / "media" / "p1.jpg").read_bytes()))
    assert len(out.getexif()) == 0
    assert max(out.size) <= 1200
    assert (tmp_path / "work" / "media" / "p1.jpg").stat().st_size < 200 * 1024


def test_more_than_six_photos_are_refused(tmp_path):
    with pytest.raises(pipeline.OnboardError, match="six"):
        make(tmp_path, photos=[tmp_path / f"{i}.jpg" for i in range(7)])


def test_read_back_is_in_arabic_and_names_every_product_unit_and_price(tmp_path):
    draft = make(tmp_path)
    text = draft["read_back_ar"]
    assert "تمر خلاص" in text and "العلبة كيلو" in text and "٣٥ درهم" in text
    assert "لم يُذكر السعر" in text  # the luqaimat
    assert draft["read_back_sha256"] == pipeline.draft_hash(draft)


def test_nothing_is_approved_without_the_flag(tmp_path):
    draft = make(tmp_path)
    with pytest.raises(pipeline.NotApproved):
        pipeline.approve(draft, approve=False, sha=draft["read_back_sha256"], when="2026-12-12T10:00:00+04:00")


def test_nothing_is_approved_unless_it_is_the_draft_that_was_read_back(tmp_path):
    draft = make(tmp_path)
    with pytest.raises(pipeline.NotApproved):
        pipeline.approve(draft, approve=True, sha="0" * 64, when="2026-12-12T10:00:00+04:00")
    changed = json.loads(json.dumps(draft))
    changed["products"][0]["price"]["value"] = 40.0  # edited after the read-back
    with pytest.raises(pipeline.NotApproved):
        pipeline.approve(changed, approve=True, sha=draft["read_back_sha256"], when="2026-12-12T10:00:00+04:00")


def test_approved_entry_is_in_the_contract_shape_with_traceable_prices(tmp_path):
    from contract.check import check_file

    draft = make(tmp_path)
    entry = pipeline.approve(draft, approve=True, sha=draft["read_back_sha256"], when="2026-12-12T10:00:00+04:00")
    entry["fixture"] = False
    entry["stickers"] = ["014"]
    assert check_file("sellers/S-01.json", entry) == []
    price = entry["products"][0]["price"]
    assert price["kind"] == "measured"
    assert price["source"].startswith("stated by the seller on 2026-12-12")
    assert entry["status"] == "open"
    assert entry["made_by"]["read_back_sha256"] == draft["read_back_sha256"]
    assert entry["intro_ar"] == draft["transcript_ar"]
    assert entry["intro_en"].startswith("Peace be upon you")


def test_stand_in_prices_are_labelled_as_invented(tmp_path):
    draft = make(tmp_path, seller_code="S-00", standin=True)
    entry = pipeline.approve(draft, approve=True, sha=draft["read_back_sha256"], when="2026-12-10T10:00:00+04:00")
    price = entry["products"][0]["price"]
    assert price["kind"] == "simulated"
    assert "STAND-IN" in price["source"]
    assert price["value"] == 35.0


def test_publish_writes_the_live_catalogue_only_after_approval(tmp_path, monkeypatch):
    from server import catalogue

    live = tmp_path / "private"
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setattr(catalogue, "PRIVATE", live)
    draft = make(tmp_path, voice_playable=True)
    pipeline.save_draft(draft, tmp_path / "work")
    assert catalogue.seller("S-01") is None  # a draft is never live
    with pytest.raises(pipeline.NotApproved):
        pipeline.publish(draft, approve=False, sha=draft["read_back_sha256"], private_dir=live, work_dir=tmp_path / "work")
    assert catalogue.seller("S-01") is None
    pipeline.publish(draft, approve=True, sha=draft["read_back_sha256"], private_dir=live, work_dir=tmp_path / "work")
    seller = catalogue.seller("S-01")
    assert seller["products"][0]["price"]["value"] == 35.0
    assert (live / "media" / "S-01" / "voice.mp3").is_file()
    assert seller["voice_note"] == "m/S-01/voice.mp3"
