"""Silah server (FastAPI). Serves the site and a handful of routes.

Skeleton from WP-02: GET /healthz, and static files from dist/site/ when it
exists, else from web/. WP-13 adds /s/<n> and /o/<n>; WP-14 adds the event
logger. Run with: OFFLINE=1 uv run uvicorn server.app:app --port 8080
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
DIST_SITE = ROOT / "dist" / "site"
WEB = ROOT / "web"
DATA = ROOT / "data"


def static_root() -> Path:
    return DIST_SITE if DIST_SITE.is_dir() else WEB


def bundle_is_fixture() -> bool:
    """True unless data/meta.json exists and says fixture false."""
    try:
        meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return meta.get("fixture") is not False


app = FastAPI(title="Silah", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    index = static_root() / "index.html"
    if index.is_file():
        return HTMLResponse(index.read_text(encoding="utf-8"))
    band = (
        '<p data-test="band" style="margin:0;padding:12px;font:700 18px sans-serif;'
        'background:#fde68a;color:#111">STAND-IN DATA, NOT A RESULT</p>'
        if bundle_is_fixture()
        else ""
    )
    return HTMLResponse(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Silah</title></head><body style=\"margin:0;font:16px sans-serif\">"
        f"{band}<main data-test=\"home\" style=\"padding:16px\"><h1>Silah</h1>"
        "<p>Silah connects. It does not sell, deliver or take payment.</p>"
        "<p>Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any "
        "government body, the festival or the sponsor.</p></main></body></html>"
    )


app.mount("/", StaticFiles(directory=static_root(), html=False, check_dir=False), name="site")
