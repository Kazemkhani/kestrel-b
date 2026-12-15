"""G6 smoke: open every route on the local server in a real browser.

Usage: uv run python scripts/smoke.py

Starts the server with OFFLINE=1 on a free port, opens every route in
scripts/routes.txt at 1280x720 and 390x844, and fails on any console error,
any failed request, any response of 400 or more, or any request to another
address. On HTML pages it checks that "STAND-IN DATA, NOT A RESULT" is
visible when data/meta.json says "fixture": true and absent when it says
false. Screenshots go to var/screens/ (gitignored) for a person to open.

Prints SMOKE OK <n> page views, or one SMOKE FAIL line per problem.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import BAND, VIEWPORTS, launch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCREENS = ROOT / "var" / "screens"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def routes() -> list[str]:
    lines = (ROOT / "scripts" / "routes.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def fixture_flag() -> bool:
    try:
        return json.loads((ROOT / "data" / "meta.json").read_text(encoding="utf-8")).get("fixture") is not False
    except (OSError, ValueError):
        return True


def start_server(port: int) -> subprocess.Popen:
    env = dict(os.environ, OFFLINE="1")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 20
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1) as r:
                if r.status == 200:
                    return proc
        except OSError:
            time.sleep(0.2)
    proc.terminate()
    raise RuntimeError("server did not answer /healthz within 20 seconds")


def slug(route: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", route).strip("-") or "root"


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    fixture = fixture_flag()
    SCREENS.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    views = 0
    proc = start_server(port)
    try:
        with sync_playwright() as p:
            browser = launch(p)
            for route in routes():
                for width, height in VIEWPORTS:
                    where = f"{route} {width}x{height}"
                    context = browser.new_context(viewport={"width": width, "height": height})
                    page = context.new_page()
                    errors: list[str] = []

                    def outside(r, errors=errors):
                        errors.append(f"request to another address: {r.request.url}")
                        r.abort()

                    page.route(re.compile(r"^(?!http://127\.0\.0\.1:%d/).*" % port), outside)
                    page.on("console", lambda m, e=errors: m.type == "error" and e.append(f"console error: {m.text}"))
                    page.on("pageerror", lambda exc, e=errors: e.append(f"page error: {exc}"))
                    # The home page's film streams in ranges and the browser cancels the ones it no longer needs
                    # (net::ERR_ABORTED): how video plays, not a failure.
                    page.on("requestfailed", lambda r, e=errors: None
                            if r.url.endswith(".mp4") and "ERR_ABORTED" in (r.failure or "")
                            else e.append(f"request failed: {r.url}"))
                    page.on(
                        "response",
                        lambda r, e=errors: r.status >= 400 and e.append(f"HTTP {r.status}: {r.url}"),
                    )
                    response = page.goto(base + route, wait_until="load")
                    if response is None:
                        errors.append("no response")
                    elif "text/html" in (response.headers.get("content-type") or ""):
                        band = page.get_by_text(BAND)
                        shown = band.count() > 0 and band.first.is_visible()
                        if fixture and not shown:
                            errors.append("stand-in band not visible while data/meta.json says fixture true")
                        if not fixture and band.count():
                            errors.append("stand-in band shown while data/meta.json says fixture false")
                    page.screenshot(path=str(SCREENS / f"{slug(route)}-{width}x{height}.png"), full_page=True)
                    problems += [f"{where}: {e}" for e in errors]
                    views += 1
                    context.close()
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    for line in problems:
        print(f"SMOKE FAIL: {line}")
    if problems:
        return 1
    print(f"SMOKE OK {views} page views, screenshots in var/screens/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
