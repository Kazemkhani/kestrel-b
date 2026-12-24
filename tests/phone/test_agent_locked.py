"""The seller line in ElevenLabs is locked: nobody starts a call with its ID alone, and recordings do not stay for ever.
The next "agentctl.py create" sends these settings, so a change here would open the live agent again."""

import json
from pathlib import Path

SPEC = Path(__file__).resolve().parents[2] / "m3" / "elevenlabs" / "silah-seller-line" / "agent.json"


def test_only_authorised_calls_and_thirty_days_of_recordings():
    settings = json.loads(SPEC.read_text(encoding="utf-8"))["platform_settings"]
    assert settings["auth"]["enable_auth"] is True
    assert 1 <= settings["privacy"]["retention_days"] <= 30  # -1 means no limit in ElevenLabs
