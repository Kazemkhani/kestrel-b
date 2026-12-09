"""G9 numbers: every number in the pitch must come from the bundle or the allowed list.

Usage: uv run python scripts/numbers.py

Off until Lane 5 creates docs/pitch/ALLOWED-NUMBERS.txt (WP-22): then every
number in docs/pitch/*.md must appear as a value in data/summary.json or
data/funnel.json, or on its own line in ALLOWED-NUMBERS.txt. Prints
NUMBERS OK, or one "NUMBERS FAIL: <file>: <number>" line per stray number.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = ROOT / "docs" / "pitch" / "ALLOWED-NUMBERS.txt"
BUNDLE_FILES = ("summary.json", "funnel.json")
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")


def normalise(text: str) -> str:
    text = text.replace(",", "")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def bundle_values() -> set[str]:
    values: set[str] = set()

    def walk(obj):
        if isinstance(obj, dict):
            if isinstance(obj.get("value"), (int, float)) and not isinstance(obj.get("value"), bool):
                values.add(normalise(repr(obj["value"])))
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    for name in BUNDLE_FILES:
        path = ROOT / "data" / name
        if path.is_file():
            walk(json.loads(path.read_text(encoding="utf-8")))
    return values


def main() -> int:
    if not ALLOWED.is_file():
        print("G9 NUMBERS: NOT YET ON (WP-22 switches it on)")
        return 0
    allowed = {normalise(line.strip()) for line in ALLOWED.read_text(encoding="utf-8").splitlines() if line.strip()}
    allowed |= bundle_values()
    failed = False
    for path in sorted((ROOT / "docs" / "pitch").glob("*.md")):
        for match in NUMBER.finditer(path.read_text(encoding="utf-8")):
            if normalise(match.group(0)) not in allowed:
                print(f"NUMBERS FAIL: {path.relative_to(ROOT).as_posix()}: {match.group(0)}")
                failed = True
    if failed:
        return 1
    print("NUMBERS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
