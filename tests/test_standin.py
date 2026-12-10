"""Tests for funnel/standin.py (WP-02 part B)."""

import json

from contract.check import check_event, check_folder
from funnel import standin


def files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def test_two_runs_are_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    standin.main(["--out", str(a)])
    standin.main(["--out", str(b)])
    assert files(a) == files(b)
    assert len(files(a)) >= 7


def test_bundle_passes_the_checker(tmp_path):
    standin.main(["--out", str(tmp_path / "bundle")])
    errors, _, fixture = check_folder(tmp_path / "bundle")
    assert errors == []
    assert fixture is True


def test_committed_bundle_matches_a_fresh_run(tmp_path):
    standin.main(["--out", str(tmp_path / "fresh")])
    assert files(tmp_path / "fresh") == files(standin.ROOT / "fixtures" / "bundle")


def test_invented_events_have_the_contract_shape():
    events = standin.load("events.json")["events"]
    assert len(events) >= 20
    for event in events:
        assert check_event(event) == [], event["event_id"]


def test_awkward_cases_are_present():
    events = standin.load("events.json")["events"]
    assert sum(e["team_device"] for e in events) == 1
    assert any(e["visitor"] is None for e in events)
    assert {e["confirm"] for e in events if e["type"] == "confirm"} == {"received", "answered", "sold"}


def funnel():
    return standin.build()["funnel.json"]


def test_team_device_event_is_excluded():
    f = funnel()
    assert f["excluded"]["team_device_events"]["value"] == 1
    # five visitors scanned (one of them twice, one with no id); the team phone is not counted
    assert f["total"]["unique_scans"]["value"] == 5


def test_after_24h_tap_is_counted_once():
    f = funnel()
    assert f["total"]["after_24h_taps"]["value"] == 1
    assert f["total"]["after_24h_enquiries_confirmed"]["value"] == 1


def test_a_tap_is_never_an_order():
    f = funnel()["total"]
    assert f["order_taps"]["value"] == 4
    assert f["enquiries_confirmed"]["value"] == 2
    assert f["orders_confirmed"]["value"] == 1


def test_every_count_is_labelled_simulated():
    f = funnel()["total"]
    assert f["order_taps"]["kind"] == "simulated"
    assert "stand-in" in f["order_taps"]["assumption"]


def test_prices_are_labelled_as_invented():
    seller = standin.build()["sellers/S-00.json"]
    for product in seller["products"]:
        assert product["price"]["source"].startswith("STAND-IN:")
        assert product["price"]["kind"] == "simulated"
        assert product["price"]["unit"] == "AED"


def test_install_never_overwrites_a_real_bundle(tmp_path):
    bundle, data = tmp_path / "bundle", tmp_path / "data"
    standin.write_bundle(standin.build(), bundle)
    data.mkdir()
    (data / "meta.json").write_text(json.dumps({"fixture": False}), encoding="utf-8")
    assert standin.install(bundle, data) is False
    assert json.loads((data / "meta.json").read_text(encoding="utf-8")) == {"fixture": False}


def test_install_fills_an_empty_data_folder(tmp_path):
    bundle, data = tmp_path / "bundle", tmp_path / "data"
    standin.write_bundle(standin.build(), bundle)
    assert standin.install(bundle, data) is True
    assert (data / "sellers" / "S-00.json").is_file()


def test_funnel_shows_taps_not_counted_so_suppression_is_never_silent():
    f = funnel()
    for block in [f["total"], *f["by_seller"].values()]:
        assert block["taps_not_counted"]["unit"] == "taps"
        assert block["taps_not_counted"]["value"] == 0
        assert "taps_not_counted_by_reason" in block
