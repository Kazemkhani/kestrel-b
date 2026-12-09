"""Shared helpers for the browser gates (G6 smoke, G7 network-off).

The browser is Playwright's Chromium driver. If SILAH_CHROME names a Chrome
executable, or Google Chrome is installed in the usual macOS place, that
browser is used; otherwise Playwright's own Chromium
(`uv run playwright install chromium`).
"""

from __future__ import annotations

import os
from pathlib import Path

MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BAND = "STAND-IN DATA, NOT A RESULT"
VIEWPORTS = [(1280, 720), (390, 844)]


def launch(playwright):
    path = os.environ.get("SILAH_CHROME") or (MAC_CHROME if Path(MAC_CHROME).is_file() else None)
    if path:
        return playwright.chromium.launch(executable_path=path, headless=True)
    return playwright.chromium.launch(headless=True)
