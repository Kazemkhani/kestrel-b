"""The hall screen fed by the real server: the real tools, the real feed and the real page, in a browser."""

from __future__ import annotations

import threading
import time

import uvicorn

from server import calls, stage

from tests.phone.conftest import publish_call_shop
from tests.web.test_design import SHOTS, browser, free_port  # noqa: F401 - a fixture
from tests.web.test_stage import until


def test_the_real_server_feeds_the_real_screen(phone, browser):  # noqa: F811
    """One order of events through the real tools and the real feed; only the translator is a stub."""
    port = free_port()
    server = uvicorn.Server(uvicorn.Config("server.app:app", host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    try:
        token = stage.open_stage("S-91", "أم سعيد", "Umm Saeed")
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"http://127.0.0.1:{port}/stage#{token}")
        calls.note_call("S-91")
        until(page, "ring")
        page.keyboard.press("a")
        publish_call_shop(phone)
        until(page, "open", 40)
        text = page.locator(".cs").inner_text()
        assert "35" in text and "20" in text and "Live call." in text
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.wait_for_timeout(1500)  # let the day open and the sticker land
        page.screenshot(path=str(SHOTS / "stage-live-real-server.png"))
        page.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
