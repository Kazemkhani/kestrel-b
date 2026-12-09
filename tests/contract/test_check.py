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
