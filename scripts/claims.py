"""G8 claims: scan words a visitor, judge or reader sees for sentences we never say.

Usage: uv run python scripts/claims.py [--root <folder>]

Reads the `forbidden` and `review` fenced blocks at the end of docs/RULES.md
(format: `regex ||| reason`, case-insensitive). Scans web/, server/ (some
pages keep their words in the code), docs/proof/,
docs/pitch/ (when there is one), JUDGES.md, README.md and LIBRARIES.md, never
docs/RULES.md itself or vendor/.
Prints "CLAIMS FAIL: <file>:<line>: <reason>" for each forbidden match
(exit 1), "CLAIMS REVIEW: <file>:<line>: <reason>" for each review match
(for a person to read; exit 0), and ends "CLAIMS OK" when nothing forbidden
is found. Review matches in CSS and Python are not listed (property names
such as "color", and code comments, are not what a visitor reads).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN = ("web", "server", "docs/proof", "docs/pitch", "JUDGES.md", "README.md", "LIBRARIES.md")
TEXT_SUFFIXES = {".html", ".css", ".js", ".json", ".md", ".txt", ".svg", ".py"}
FENCE = re.compile(r"^```(forbidden|review)\s*$(.*?)^```\s*$", re.M | re.S)


def load_rules(rules_path: Path) -> dict[str, list[tuple[re.Pattern, str]]]:
    text = rules_path.read_text(encoding="utf-8")
    rules: dict[str, list[tuple[re.Pattern, str]]] = {"forbidden": [], "review": []}
    for kind, body in FENCE.findall(text):
        for line in body.splitlines():
            if "|||" not in line:
                continue
            pattern, reason = (part.strip() for part in line.split("|||", 1))
            rules[kind].append((re.compile(pattern, re.I), reason))
    if not rules["forbidden"]:
        raise SystemExit(f"CLAIMS FAIL: {rules_path}: no forbidden block found")
    return rules


def files(root: Path) -> list[Path]:
    found = []
    for name in SCAN:
        path = root / name
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            found += [p for p in path.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
    skip = {root / "docs" / "RULES.md"}
    return sorted(p for p in found if p not in skip and "vendor" not in p.relative_to(root).parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=str(ROOT))
    root = Path(parser.parse_args(argv).root).resolve()
    rules = load_rules(root / "docs" / "RULES.md")
    failed = False
    for path in files(root):
        rel = path.relative_to(root).as_posix()
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for pattern, reason in rules["forbidden"]:
                if pattern.search(line):
                    print(f"CLAIMS FAIL: {rel}:{number}: {reason}")
                    failed = True
            if path.suffix in (".css", ".py"):
                continue
            for pattern, reason in rules["review"]:
                if pattern.search(line):
                    print(f"CLAIMS REVIEW: {rel}:{number}: {reason}")
    if failed:
        return 1
    print("CLAIMS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
