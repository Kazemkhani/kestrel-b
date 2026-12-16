"""The simulated personas (m3/elevenlabs/silah-seller-line/personas.json) are grounded: every trait cites a
source line that holds its quote. Sources in this repository are always checked; the research folder and the
Saqi repository are checked when they are on this machine (SILAH_RESEARCH_DIR, SILAH_SAQI_DIR)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PERSONAS = json.loads((ROOT / "m3" / "elevenlabs" / "silah-seller-line" / "personas.json").read_text(encoding="utf-8"))
RESEARCH = Path(os.environ.get("SILAH_RESEARCH_DIR", Path.home() / "work" / "opportunities-2026-12" / "tatweer"))
SAQI = Path(os.environ.get("SILAH_SAQI_DIR", Path.home() / "work" / "tatweer-build" / "saqi"))


def source_line(source: str) -> str | None:
    """The cited line's text, or None when that source is not on this machine."""
    path, line = source.rsplit(":", 1)
    n = int(line)
    if path.startswith("kestrel-a:"):
        if not (SAQI / ".git").exists():
            return None
        out = subprocess.run(["git", "-C", str(SAQI), "show", "origin/main:" + path.split(":", 1)[1]],
                             capture_output=True, text=True)
        return out.stdout.splitlines()[n - 1] if out.returncode == 0 else None
    base = RESEARCH if path.startswith("tatweer/") else ROOT
    file = base / path.removeprefix("tatweer/")
    if not file.is_file():
        assert base != ROOT, f"{path} is not in this repository"
        return None
    return file.read_text(encoding="utf-8").splitlines()[n - 1]


def test_every_trait_cites_a_line_that_holds_its_quote():
    checked = 0
    for pid, persona in PERSONAS["personas"].items():
        assert persona["traits"], pid
        for t in persona["traits"]:
            text = source_line(t["source"])
            if text is not None:
                assert t["quote"] in text, f"{pid}: {t['source']} does not hold {t['quote']!r}"
                checked += 1
    assert checked >= 6  # at least the in-repository sources


def test_personas_are_labelled_simulated_and_never_testers():
    about = PERSONAS["_about"]
    assert "SIMULATED" in about and "never testers" in about
    for persona in PERSONAS["personas"].values():
        assert "tester" not in (persona["title"] + persona["caller"]).lower()


def test_the_six_asked_for_personas_are_present():
    ids = set(PERSONAS["personas"])
    assert {"p1_liwa_dates_shop", "p2a_only_two", "p2b_declines", "p3_urdu_worker", "p4_who_is_this",
            "p5_price_changes", "p6_injection"} <= ids
