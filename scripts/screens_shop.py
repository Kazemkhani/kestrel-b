"""Phone-size screenshots of the stand-in shop, taken from the local server.

Usage: uv run python scripts/screens_shop.py

Starts the server with OFFLINE=1 on a free port, opens /s/000 in each of the
seven visitor languages at 390x844 (device scale 2), and in English and
Arabic presses "Order on WhatsApp" to reach the demo-order page, and writes full-page PNGs to web/shop/screens/. These are the
Check-in 2 fallback while the public deploy (WP-04) waits. Every image shows
the stand-in band; web/shop/README.md labels them "Not live".
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import launch  # noqa: E402
from smoke import free_port, start_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def whole_page(page) -> None:
    """Ready a page for one tall picture: scroll through once so the lazy stills load, and let the phone's
    sticky order bar sit in its place in the page (a tall picture has no screen bottom to keep it at)."""
    page.evaluate("""async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) {
        window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); }""")
    page.add_style_tag(content=".order-bar { position: static !important; }")
    page.wait_for_load_state("networkidle")
OUT = ROOT / "web" / "shop" / "screens"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["SILAH_SITE"] = "web"
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(port)
    written = []
    try:
        with sync_playwright() as p:
            browser = launch(p)
            for lang in ("en", "ar", "hi", "ur", "ml", "ru", "zh"):
                context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
                page = context.new_page()
                page.goto(f"{base}/s/000?lang={lang}", wait_until="load")
                whole_page(page)
                shop = OUT / f"s-000-{lang}-390x844.png"
                page.screenshot(path=str(shop), full_page=True)
                written += [shop]
                if lang in ("en", "ar"):
                    page.locator("[data-test=order-button]").click()
                    page.wait_for_url("**/o/000?**")
                    whole_page(page)
                    demo = OUT / f"o-000-{lang}-390x844.png"
                    page.screenshot(path=str(demo), full_page=True)
                    written.append(demo)
                context.close()
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    for path in written:
        print(f"SCREEN {path.relative_to(ROOT).as_posix()} {path.stat().st_size} bytes")
    print(f"SCREENS OK {len(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
