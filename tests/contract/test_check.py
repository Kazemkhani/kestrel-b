"""Tests for contract/check.py. Every bad example is built here, at run time,
so no committed file holds a real-looking number for the guard to find."""

import copy
import json

import pytest

from contract.check import check_event, check_folder

PLACEHOLDER = "971000000000"


def number(value=3.0, unit="scans", kind="simulated"):
    obj = {"value": value, "unit": unit, "kind": kind, "source": "invented for a test"}
    if kind == "simulated":
        obj["assumption"] = "a number made up inside a unit test"
    return obj


def metrics():
    return {
        "stickers_placed": number(),
        "unique_scans": number(),
        "languages_chosen": {"ar": number(), "en": number()},
        "order_taps": number(),
        "enquiries_confirmed": number(),
        "orders_confirmed": number(),
        "after_24h_taps": number(),
        "after_24h_enquiries_confirmed": number(),
        "taps_not_counted": number(),
        "taps_not_counted_by_reason": {},
    }


def good_bundle():
    stickers = [
        {"number": f"{n:03d}", "seller_code": None, "bound_at": None, "placement": "spare"}
        for n in range(1, 61)
    ]
    stickers[0] = {
        "number": "001",
        "seller_code": "S-00",
        "bound_at": "2026-12-10T09:00:00+04:00",
        "placement": "stall",
    }
    return {
        "meta.json": {
            "fixture": True,
            "contract_version": "1",
            "product": "silah",
            "built_at": "2026-12-10T09:00:00+04:00",
            "commit": "stand-in",
            "period": {"from": "2026-12-12", "to": "2026-12-19"},
            "sources": [],
            "languages": ["ar", "en"],
        },
        "sellers/S-00.json": {
            "fixture": True,
            "seller_code": "S-00",
            "stall_name": {"ar": "كشك", "en": "Stall S-00"},
            "market": {"name_en": "Stand-in market", "name_ar": "سوق", "town": "none"},
            "stall_kind": "dates",
            "products": [
                {
                    "product_id": "dates-1kg",
                    "names": {"ar": "تمر", "en": "Dates"},
                    "price": number(30.0, "AED"),
                    "unit_label": {"ar": "علبة", "en": "box"},
                    "photo": None,
                }
            ],
            "intro_ar": "نص",
            "intro_en": "text",
            "delivery": {"ar": "نص", "en": "text"},
            "machine_translated_languages": [],
            "consent_tier": None,
            "voice_playable": False,
            "voice_note": None,
            "stickers": ["001"],
            "status": "open",
        },
        "stickers.json": {"fixture": True, "stickers": stickers},
        "funnel.json": {
            "fixture": True,
            "period": {"from": "2026-12-12", "to": "2026-12-19"},
            "excluded": {"team_device_events": number(), "fixture_events": number()},
            "total": metrics(),
            "by_seller": {"S-00": metrics()},
        },
        "arcs.json": {
            "fixture": True,
            "stalls": [{"seller_code": "S-00", "point": None, "point_why_missing": "stand-in"}],
            "arcs": [],
        },
        "summary.json": {
            "fixture": True,
            "headline": [
                {"id": "after_24h", "number": number(), "points_to": "funnel.json#/total/after_24h_taps"}
            ],
        },
        "morning/S-00/2026-12-11.json": {
            "fixture": True,
            "seller_code": "S-00",
            "date": "2026-12-11",
            "counts_used": {"order_taps": number()},
            "text_ar": "صباح الخير",
            "text_en": "Good morning",
            "audio": None,
            "text_checked_by_role": None,
        },
    }


def write(folder, bundle):
    for rel, data in bundle.items():
        path = folder / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def run(tmp_path, bundle):
    write(tmp_path, bundle)
    return check_folder(tmp_path)


def test_good_bundle_passes(tmp_path):
    errors, n, fixture = run(tmp_path, good_bundle())
    assert errors == []
    assert n == 7
    assert fixture is True


def test_empty_folder_fails(tmp_path):
    errors, _, _ = check_folder(tmp_path)
    assert errors


def test_fixture_flag_missing(tmp_path):
    b = good_bundle()
    del b["arcs.json"]["fixture"]
    errors, _, _ = run(tmp_path, b)
    assert any("fixture" in e for e in errors)


def test_fixture_flags_disagree(tmp_path):
    b = good_bundle()
    b["arcs.json"]["fixture"] = False
    errors, _, _ = run(tmp_path, b)
    assert any("disagree" in e for e in errors)


def test_number_object_without_kind(tmp_path):
    b = good_bundle()
    del b["funnel.json"]["total"]["order_taps"]["kind"]
    errors, _, _ = run(tmp_path, b)
    assert any("kind" in e for e in errors)


def test_simulated_without_assumption(tmp_path):
    b = good_bundle()
    del b["funnel.json"]["total"]["order_taps"]["assumption"]
    errors, _, _ = run(tmp_path, b)
    assert any("assumption" in e for e in errors)


def test_null_without_why_missing(tmp_path):
    b = good_bundle()
    b["funnel.json"]["total"]["order_taps"]["value"] = None
    errors, _, _ = run(tmp_path, b)
    assert any("why_missing" in e for e in errors)


def test_null_with_why_missing_passes(tmp_path):
    b = good_bundle()
    b["funnel.json"]["total"]["order_taps"]["value"] = None
    b["funnel.json"]["total"]["order_taps"]["why_missing"] = "no taps were logged yet"
    errors, _, _ = run(tmp_path, b)
    assert errors == []


def test_series_lengths_must_match(tmp_path):
    b = good_bundle()
    b["summary.json"]["series"] = {
        "years": [2025, 2026],
        "values": [1.0],
        "kind": "measured",
        "unit": "scans",
        "source": "test",
    }
    errors, _, _ = run(tmp_path, b)
    assert any("series" in e for e in errors)


def test_meta_wrong_product(tmp_path):
    b = good_bundle()
    b["meta.json"]["product"] = "saqi"
    errors, _, _ = run(tmp_path, b)
    assert any("product" in e for e in errors)


def test_missing_required_key(tmp_path):
    b = good_bundle()
    del b["funnel.json"]["by_seller"]
    errors, _, _ = run(tmp_path, b)
    assert any("by_seller" in e for e in errors)


def test_real_looking_number_fails(tmp_path):
    b = good_bundle()
    real_looking = "9715" + "01234567"  # built here so no committed file holds it
    b["sellers/S-00.json"]["intro_en"] = "call " + real_looking
    errors, _, _ = run(tmp_path, b)
    assert any("phone" in e for e in errors)


def test_local_mobile_shape_fails(tmp_path):
    b = good_bundle()
    b["sellers/S-00.json"]["intro_en"] = "call " + "05" + "01234567"
    errors, _, _ = run(tmp_path, b)
    assert any("phone" in e for e in errors)


def test_placeholder_number_passes(tmp_path):
    b = good_bundle()
    b["sellers/S-00.json"]["intro_en"] = "placeholder " + PLACEHOLDER
    errors, _, _ = run(tmp_path, b)
    assert errors == []


def test_stickers_missing_060(tmp_path):
    b = good_bundle()
    b["stickers.json"]["stickers"] = [s for s in b["stickers.json"]["stickers"] if s["number"] != "060"]
    errors, _, _ = run(tmp_path, b)
    assert any("060" in e for e in errors)


def test_sticker_000_is_never_in_stickers_json(tmp_path):
    b = good_bundle()
    b["stickers.json"]["stickers"].append(
        {"number": "000", "seller_code": "S-00", "bound_at": None, "placement": "stall"}
    )
    errors, _, _ = run(tmp_path, b)
    assert any("000" in e for e in errors)


def test_rehearsal_sticker_bound_to_real_seller_fails(tmp_path):
    b = good_bundle()
    b["stickers.json"]["stickers"].append(
        {"number": "090", "seller_code": "S-02", "bound_at": None, "placement": "stall"}
    )
    errors, _, _ = run(tmp_path, b)
    assert any("090" in e for e in errors)


def test_rehearsal_sticker_bound_to_rehearsal_seller_passes(tmp_path):
    b = good_bundle()
    b["stickers.json"]["stickers"].append(
        {"number": "090", "seller_code": "S-90", "bound_at": None, "placement": "stall"}
    )
    errors, _, _ = run(tmp_path, b)
    assert errors == []


def test_seller_file_name_must_match_code(tmp_path):
    b = good_bundle()
    b["sellers/S-00.json"]["seller_code"] = "S-01"
    errors, _, _ = run(tmp_path, b)
    assert any("seller_code" in e for e in errors)


def test_price_must_be_aed(tmp_path):
    b = good_bundle()
    b["sellers/S-00.json"]["products"][0]["price"]["unit"] = "USD"
    errors, _, _ = run(tmp_path, b)
    assert any("AED" in e for e in errors)


GOOD_EVENT = {
    "event_id": "0123456789abcdef",
    "ts": "2026-12-12T17:42:10+04:00",
    "type": "tap",
    "sticker": "014",
    "seller_code": "S-02",
    "product_id": "khalas-1kg",
    "lang": "ar",
    "emirate": None,
    "visitor": "v-abc",
    "order_code": "S02-7K3QMA",
    "confirm": None,
    "team_device": False,
    "fixture": False,
}


def test_good_event_passes():
    assert check_event(GOOD_EVENT) == []


@pytest.mark.parametrize(
    "key,bad",
    [
        ("type", "click"),
        ("emirate", "doha"),
        ("lang", "fr"),
        ("ts", "2026-12-12 17:42"),
        ("order_code", "S02-7K3QOA"),
        ("order_code", "S02-7K3"),
        ("order_code", "S02-7K3QMAB"),
        ("confirm", "maybe"),
        ("team_device", "no"),
    ],
)
def test_bad_event_fails(key, bad):
    event = copy.deepcopy(GOOD_EVENT)
    event[key] = bad
    assert check_event(event)


def test_event_with_extra_personal_key_fails():
    event = copy.deepcopy(GOOD_EVENT)
    event["ip"] = "anything"
    assert check_event(event)


def test_funnel_must_show_taps_not_counted(tmp_path):
    b = good_bundle()
    del b["funnel.json"]["total"]["taps_not_counted"]
    errors, _, _ = run(tmp_path, b)
    assert any("taps_not_counted" in e for e in errors)


# Voice-made entries (added at v1 on 10 December 2026): every price must be read
# by code from the seller's words, and those words must be in the transcript.


def voice_made(bundle):
    seller = bundle["sellers/S-00.json"]
    seller["transcript_ar"] = "عندنا تمر، العلبة كيلو بخمسة وثلاثين درهم. واللقيمات السعر نتفق عليه."
    seller["made_by"] = {"speech_to_text": "scribe_v3", "text_model": "gemini-3.8-flash"}
    seller["languages"] = ["ar", "en", "hi", "ur", "ml", "ru", "zh"]
    product = seller["products"][0]
    product["price"] = number(35.0, "AED")  # simulated: a transcript is published only for the stand-in
    product["quotes"] = {"name": "تمر", "unit": "العلبة كيلو", "price": "بخمسة وثلاثين درهم"}
    missing = copy.deepcopy(product)
    missing["product_id"] = "luqaimat"
    missing["quotes"] = {"name": "اللقيمات", "unit": None, "price": None}
    missing["price"] = {
        "value": None,
        "unit": "AED",
        "kind": "simulated",
        "source": "voice note",
        "assumption": "invented for a test",
        "why_missing": "the seller did not say a price",
    }
    seller["products"].append(missing)
    return bundle


def test_voice_made_entry_with_traceable_prices_passes(tmp_path):
    errors, _, _ = run(tmp_path, voice_made(good_bundle()))
    assert errors == []


def test_voice_made_price_not_read_from_its_quote_fails(tmp_path):
    b = voice_made(good_bundle())
    b["sellers/S-00.json"]["products"][0]["price"]["value"] = 40.0
    errors, _, _ = run(tmp_path, b)
    assert any("not the number in the seller's words" in e for e in errors)


def test_voice_made_price_quote_not_in_transcript_fails(tmp_path):
    b = voice_made(good_bundle())
    b["sellers/S-00.json"]["products"][0]["quotes"]["price"] = "بأربعين درهم"
    b["sellers/S-00.json"]["products"][0]["price"]["value"] = 40.0
    errors, _, _ = run(tmp_path, b)
    assert any("not in the transcript" in e for e in errors)


def test_voice_made_price_without_a_quote_must_be_null(tmp_path):
    b = voice_made(good_bundle())
    b["sellers/S-00.json"]["products"][1]["price"] = number(15.0, "AED")
    errors, _, _ = run(tmp_path, b)
    assert any("no price words" in e for e in errors)


def test_new_languages_are_known(tmp_path):
    b = good_bundle()
    b["meta.json"]["languages"] = ["ar", "en", "hi", "ur", "ml", "ru", "zh"]
    errors, _, _ = run(tmp_path, b)
    assert errors == []
    b["meta.json"]["languages"] = ["xx"]
    errors, _, _ = run(tmp_path, b)
    assert any("unknown language" in e for e in errors)


def test_voice_playable_needs_a_voice_note(tmp_path):
    b = good_bundle()
    b["sellers/S-00.json"]["voice_playable"] = True
    errors, _, _ = run(tmp_path, b)
    assert any("voice_note" in e for e in errors)


def test_voice_made_price_quoting_part_of_a_number_fails(tmp_path):
    b = voice_made(good_bundle())
    product = b["sellers/S-00.json"]["products"][0]
    product["quotes"]["price"] = "وثلاثين درهم"  # 35 cut to 30
    product["price"]["value"] = 30.0
    errors, _, _ = run(tmp_path, b)
    assert any("part of a number" in e for e in errors)


def test_an_entry_without_her_transcript_may_not_hold_her_raw_words(tmp_path):
    """A real seller's entry: she heard the read-back, never the quotes the price was read from."""
    b = voice_made(good_bundle())
    del b["sellers/S-00.json"]["transcript_ar"]  # not published by default (seller privacy)
    errors, _, _ = run(tmp_path, b)
    assert any("raw words (quotes) are never in a public entry" in e for e in errors)
    for product in b["sellers/S-00.json"]["products"]:
        del product["quotes"]
    errors, _, _ = run(tmp_path, b)
    assert errors == []


def test_a_transcript_is_refused_on_an_entry_with_real_prices(tmp_path):
    b = voice_made(good_bundle())
    errors, _, _ = run(tmp_path, b)
    assert errors == []  # the stand-in: simulated prices
    b["sellers/S-00.json"]["products"][0]["price"]["kind"] = "measured"  # a real seller's price
    errors, _, _ = run(tmp_path, b)
    assert any("transcript_ar is published only for the invented stand-in" in e for e in errors)
