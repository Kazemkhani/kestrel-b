"""Guard: stop a key, a phone number or a private file from being committed.

Usage: uv run python scripts/guard.py   (run from anywhere inside the repository)

Checks every tracked and staged file (git ls-files plus
git diff --cached --name-only). Prints GUARD OK, or one
"GUARD FAIL: <file>: <reason>" line per problem and exits 1.

Fails on: a private key header; a Google service-account JSON; a Google
or ElevenLabs API-key-shaped string; a run of 9 or more digits beginning 971 or 05 (or a UAE
mobile number written with spaces or hyphens) other than the placeholder
971000000000; a file named .env; a file over 5 MB outside data/frames/ and
vendor/; any path under private/ or var/.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PLACEHOLDER_NUMBER = "971000000000"
MAX_BYTES = 5 * 1024 * 1024
BIG_FILE_ALLOWED = ("data/frames/", "vendor/")
# The home page's film (two cuts, each under FILM_MAX_BYTES) is the one other big file allowed.
FILM_DIR = "web/shop/film/"
FILM_MAX_BYTES = 12 * 1024 * 1024
FORBIDDEN_DIRS = ("private/", "var/")

# Patterns are assembled from parts so this file does not match itself.
KEY_HEADER = re.compile("-----BEGIN " + r"(?:[A-Z0-9]+ )*" + "PRIVATE KEY-----")
API_KEY = re.compile(r"(?<![A-Za-z0-9_-])" + "AI" + r"za[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])")
# ElevenLabs API keys: "sk_" then 48 hexadecimal characters (checked against the
# shape of the team's key on 10 Dec 2026 without printing it).
ELEVENLABS_KEY = re.compile(r"(?<![A-Za-z0-9_])" + "s" + "k_" + r"[0-9a-f]{40,}(?![0-9a-f])")
SA_PRIVATE = re.compile(r'"private_key"\s*:')
SA_EMAIL = re.compile(r'"client_email"\s*:')
# A digit run bounded by characters that are not letters or digits, so a run
# inside a hexadecimal hash (uv.lock) is not mistaken for a phone number.
PHONE_RUN = re.compile(r"(?<![0-9A-Za-z])(?:971[0-9]{6,}|05[0-9]{7,})(?![0-9A-Za-z])")
PHONE_SPACED = re.compile(r"(?<![0-9A-Za-z])(?:\+?971|0)[ -]?5[0-9][ -]?[0-9]{3}[ -]?[0-9]{4}(?![0-9A-Za-z])")


def git_lines(root: Path, *args: str) -> list[str]:
    out = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def files_to_check(root: Path) -> list[str]:
    tracked = git_lines(root, "ls-files")
    staged = git_lines(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR")
    return sorted(set(tracked) | set(staged))


def check_file(root: Path, rel: str) -> list[str]:
    problems = []
    if any(rel.startswith(d) or f"/{d}" in rel for d in FORBIDDEN_DIRS):
        problems.append("path under private/ or var/ is never committed")
    if Path(rel).name == ".env":
        problems.append("a .env file is never committed (list names in .env.example)")
    path = root / rel
    if not path.is_file():
        return problems
    size = path.stat().st_size
    if rel.startswith(FILM_DIR) and rel.endswith(".mp4"):
        if size > FILM_MAX_BYTES:
            problems.append(f"film over 12 MB ({size} bytes)")
    elif size > MAX_BYTES and not rel.startswith(BIG_FILE_ALLOWED):
        problems.append(f"file over 5 MB ({size} bytes) outside data/frames/ and vendor/")
    text = path.read_bytes().decode("utf-8", errors="replace")
    if KEY_HEADER.search(text):
        problems.append("private key header")
    if SA_PRIVATE.search(text) and SA_EMAIL.search(text):
        problems.append("Google service-account JSON (private_key with client_email)")
    if API_KEY.search(text):
        problems.append("API key-shaped string")
    if ELEVENLABS_KEY.search(text):
        problems.append("ElevenLabs key-shaped string")
    for pattern in (PHONE_RUN, PHONE_SPACED):
        for match in pattern.finditer(text):
            if match.group(0) != PLACEHOLDER_NUMBER:
                line = text.count("\n", 0, match.start()) + 1
                problems.append(f"phone-shaped number at line {line} (only the placeholder 971000000000 is allowed)")
    return problems


def main() -> int:
    try:
        root = Path(git_lines(Path.cwd(), "rev-parse", "--show-toplevel")[0])
    except (subprocess.CalledProcessError, IndexError):
        print("GUARD FAIL: .: not inside a git repository")
        return 1
    failed = False
    for rel in files_to_check(root):
        for problem in check_file(root, rel):
            print(f"GUARD FAIL: {rel}: {problem}")
            failed = True
    if failed:
        return 1
    print("GUARD OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
