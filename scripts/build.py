"""Build the site folder and the single offline file.

Usage: uv run python scripts/build.py

Copies web/ into a fresh dist/site/, leaving out every README and other
internal note (.md files, except a library's licence). data/ is not copied: the
server reads it from the image and no page fetches it. Writes dist/site/version.json (commit, built_at in UAE
time, fixture from data/meta.json), and writes dist/silah-offline.html.

The offline file inlines every asset listed in web/offline-manifest.json
(owned by Lane 4) into one page, as an asset map the web code reads instead
of fetching:

    {"entry": "shop/offline.html", "assets": ["shop/shop.css"]}

Paths are relative to dist/site/. The entry page gets, before </head>, a
script that sets window.SILAH_ASSETS = {path: text, or a data: URL for
binary files}. Until the manifest exists, the build writes a minimal offline
page with the stand-in band and says so on its last line.

Prints BUILD OK <bytes of the offline file>.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = DIST / "site"
OFFLINE = DIST / "silah-offline.html"
UAE = timezone(timedelta(hours=4))
TEXT_TYPES = {".html", ".css", ".js", ".json", ".txt", ".md", ".svg"}


def skip(folder: str, names: list[str]) -> set[str]:
    """What never reaches the public site: build leftovers and our own notes. A library's licence does travel
    with the library (web/shop/vendor/LICENSE-*.md)."""
    junk = {n for n in names if n in ("__pycache__", ".DS_Store") or n.endswith(".pyc")}
    return junk | {n for n in names if n.endswith(".md") and not n.startswith("LICENSE")}


BAND = "STAND-IN DATA, NOT A RESULT"


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def fixture_flag() -> bool:
    try:
        return json.loads((ROOT / "data" / "meta.json").read_text(encoding="utf-8")).get("fixture") is not False
    except (OSError, ValueError):
        return True


def copy_site() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "web", SITE, ignore=skip)


def write_version(fixture: bool) -> None:
    commit = git("rev-parse", "HEAD") or "unknown"
    if git("status", "--porcelain"):
        commit += "-dirty"
    version = {
        "commit": commit,
        "built_at": datetime.now(UAE).replace(microsecond=0).isoformat(),
        "fixture": fixture,
    }
    (SITE / "version.json").write_text(json.dumps(version, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def asset_value(path: Path) -> str:
    if path.suffix in TEXT_TYPES:
        return path.read_text(encoding="utf-8")
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def offline_from_manifest(manifest: dict) -> str:
    entry = SITE / manifest["entry"]
    html = entry.read_text(encoding="utf-8")
    assets = {rel: asset_value(SITE / rel) for rel in manifest.get("assets", [])}
    payload = json.dumps(assets, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    script = f"<script>window.SILAH_ASSETS = {payload};</script>"
    if "</head>" not in html:
        raise ValueError(f"{manifest['entry']} has no </head> to inline the asset map before")
    return html.replace("</head>", script + "</head>", 1)


def offline_placeholder(fixture: bool) -> str:
    band = f'<p data-test="band" class="band">{BAND}</p>' if fixture else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Silah offline</title>"
        "<style>body{margin:0;font:16px sans-serif}.band{margin:0;padding:12px;"
        "font-weight:700;font-size:18px;background:#fde68a;color:#111}main{padding:16px}</style>"
        f"</head><body>{band}<main><h1>Silah</h1><p>Offline build: no pages listed yet</p></main></body></html>"
    )


def main() -> int:
    fixture = fixture_flag()
    copy_site()
    write_version(fixture)
    manifest_path = ROOT / "web" / "offline-manifest.json"
    if manifest_path.is_file():
        html = offline_from_manifest(json.loads(manifest_path.read_text(encoding="utf-8")))
        note = ""
    else:
        html = offline_placeholder(fixture)
        note = " (offline build: no pages listed yet in web/offline-manifest.json)"
    OFFLINE.write_text(html, encoding="utf-8")
    print(f"BUILD OK {OFFLINE.stat().st_size}{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
