"""The demo seller S-00 (Umm Hamad's Dates, Liwa, invented), made by voice to shop from an invented voice note.

The real run (ElevenLabs Scribe and Gemini on Vertex AI, 16 Dec 2026) was
recorded in fixtures/inputs/voice/S-00/model-record.json. Replaying it on the
committed audio and pictures, with no network, must give the committed
catalogue byte for byte: the pipeline is deterministic once the models are fixed.
"""

import hashlib
import json
from pathlib import Path

from contract.check import check_file
from onboard import pipeline, providers

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "fixtures" / "inputs" / "voice" / "S-00"


def replay(tmp_path):
    record = json.loads((D / "model-record.json").read_text(encoding="utf-8"))
    draft = pipeline.make_draft(
        seller_code="S-00",
        audio_path=D / "voice-note.mp3",
        photo_paths=[D / f"photo-{i}.jpg" for i in range(1, 5)],
        models=providers.Replay(record),
        market={"name_en": "Liwa", "name_ar": "ليوا", "town": "liwa"},
        stall_kind="dates",
        date="2026-12-16",
        work_dir=tmp_path,
        voice_playable=True,
        standin=True,
        stall_name={"ar": "تمور أم حمد، ليوا"},
        publish_transcript=True,
    )
    return draft


def test_replay_and_her_corrections_give_the_committed_catalogue_byte_for_byte(tmp_path):
    draft = replay(tmp_path)
    entry = pipeline.approve(
        draft, approve=True, sha=draft["read_back_sha256"], when="2026-12-16T00:15:00+04:00", media_base="shop/standin/S-00"
    )
    corrections = json.loads((D / "corrections.json").read_text(encoding="utf-8"))  # her wording fixes at approval
    entry = pipeline.apply_corrections(entry, corrections)
    text = json.dumps(entry, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    assert text == (D / "catalogue.json").read_text(encoding="utf-8")


def test_a_correction_never_changes_a_price():
    import pytest

    entry = json.loads((D / "catalogue.json").read_text(encoding="utf-8"))
    with pytest.raises(pipeline.OnboardError):
        pipeline.apply_corrections(entry, {"products": {"khalas-dates": {"price": {"value": 1}}}})
    with pytest.raises(pipeline.OnboardError):
        pipeline.apply_corrections(entry, {"transcript_ar": "x"})


def test_the_stand_in_price_she_did_not_say_is_null(tmp_path):
    entry = json.loads((D / "catalogue.json").read_text(encoding="utf-8"))
    by_id = {p["product_id"]: p for p in entry["products"]}
    script = json.loads((D / "script.json").read_text(encoding="utf-8"))["text_ar"]
    assert "والسعر نتفق عليه" in script  # the luqaimat: no price said
    luqaimat = next(p for p in entry["products"] if p["quotes"]["name"] == "اللقيمات")
    assert luqaimat["price"]["value"] is None
    assert luqaimat["quotes"]["price"] is None
    priced = [p for p in by_id.values() if p["price"]["value"] is not None]
    for p in priced:  # every price is the number in her words, in her transcript
        assert pipeline.numbers.price_in_transcript(p["quotes"]["price"], entry["transcript_ar"]) == (p["price"]["value"], None)


def test_the_stand_in_is_labelled_and_passes_the_checker():
    entry = json.loads((D / "catalogue.json").read_text(encoding="utf-8"))
    assert all("STAND-IN" in p["price"]["source"] for p in entry["products"])
    assert entry["languages"] == ["ar", "en", "hi", "ur", "ml", "ru", "zh"]
    assert check_file("sellers/S-00.json", dict(entry, fixture=True)) == []


def test_the_stand_in_media_are_the_files_the_entry_names():
    entry = json.loads((D / "catalogue.json").read_text(encoding="utf-8"))
    named = {entry["voice_note"]} | {p["photo"] for p in entry["products"] if p["photo"]}
    on_disk = {f"shop/standin/S-00/{f.name}" for f in (ROOT / "web" / "shop" / "standin" / "S-00").iterdir() if not f.name.startswith("listen")}
    assert on_disk - {"shop/standin/S-00/voice.json"} == named


def test_the_measured_voice_note_is_the_one_that_plays():
    """voice.json (loudness, phrase times) was measured from voice.mp3: a new recording must be measured again."""
    folder = ROOT / "web" / "shop" / "standin" / "S-00"
    measured = json.loads((folder / "voice.json").read_text(encoding="utf-8"))
    assert measured["audio_sha256"] == hashlib.sha256((folder / measured["audio"]).read_bytes()).hexdigest()
    assert (ROOT / "web" / "shop" / "standin" / "S-00" / "voice.mp3").read_bytes() == (D / "voice-note.mp3").read_bytes()
