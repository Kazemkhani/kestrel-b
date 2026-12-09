"""G7 network-off: open dist/silah-offline.html from disk with the network blocked.

Usage: uv run python scripts/offline_check.py   (after scripts/build.py)

Every request that is not file:, data: or blob: is aborted. Fails on any
console error, any aborted request, or any selector in
scripts/offline_selectors.txt that is missing from the page.

Prints OFFLINE OK <n> selectors, or one OFFLINE FAIL line per problem.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import launch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OFFLINE = ROOT / "dist" / "silah-offline.html"
LOCAL_SCHEMES = ("file:", "data:", "blob:")


def selectors() -> list[str]:
    lines = (ROOT / "scripts" / "offline_selectors.txt").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def main() -> int:
    if not OFFLINE.is_file():
        print(f"OFFLINE FAIL: {OFFLINE.relative_to(ROOT)} is missing (run scripts/build.py)")
        return 1
    problems: list[str] = []
    wanted = selectors()
    with sync_playwright() as p:
        browser = launch(p)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        page = context.new_page()

        def block(route):
            if route.request.url.startswith(LOCAL_SCHEMES):
                route.continue_()
            else:
                problems.append(f"blocked request to {route.request.url}")
                route.abort()

        page.route("**/*", block)
        page.on("console", lambda m: m.type == "error" and problems.append(f"console error: {m.text}"))
        page.on("pageerror", lambda exc: problems.append(f"page error: {exc}"))
        page.goto(OFFLINE.as_uri(), wait_until="load")
        for selector in wanted:
            if page.locator(selector).count() == 0:
                problems.append(f"selector {selector} not found")
        browser.close()
    for line in problems:
        print(f"OFFLINE FAIL: {line}")
    if problems:
        return 1
    print(f"OFFLINE OK {len(wanted)} selectors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
