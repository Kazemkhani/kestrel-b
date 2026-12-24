"""Screenshots of the phone-first pages: the order form, the buyer's order page at each step, and runner R-00's page.

Usage: uv run python scripts/screens_phone.py [--out docs/screens/phone]

Everything runs on stand-ins in a temporary folder that is deleted afterwards: a private registry binding
sticker 001 to the stand-in seller S-00 (the fictional sample shop) as a "call me through Silah" shop, with
stand-in runner R-00, and requests from a fictional 555 test number. The flow goes through the real routes:
the tap, the form, the seller line's tool (her yes), the runner's two taps. Pictures at 390 x 844 (device
scale 2) and 1440 x 900, in English and Arabic. Last line: "SCREENS OK <n>" or "SCREENS FAIL: <reason>".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import launch  # noqa: E402
from smoke import free_port, start_server  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from server import call_token, visitor  # noqa: E402
from tests import spoken  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RUNNER_TOKEN = "R00" + "x" * 29


BUYERS: list[str] = []


def make_buyers(n: int) -> None:
    """Stand-in buyers: signed visitor cookies issued two minutes ago, each with a scan of sticker 001 a minute
    ago (a request needs an aged cookie and a shop view at least 30 seconds before). Written before the server
    starts, so its first read of the events sees them."""
    from datetime import datetime, timedelta

    from server import events

    for _ in range(n):
        cookie = visitor.issue(now=time.time() - 120)
        events.record("scan", "001", "S-00", visitor=cookie.split(".")[0], fixture=True,
                      now=datetime.now(events.UAE) - timedelta(minutes=1))
        BUYERS.append(cookie)


def buyer_cookie() -> dict:
    return {"Cookie": f"{visitor.COOKIE}={BUYERS.pop(0)}"}


def post(base: str, path: str, data: dict, headers: dict | None = None, as_json: bool = False) -> tuple[int, str]:
    body = json.dumps(data).encode() if as_json else urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(base + path, data=body, method="POST", headers={
        "content-type": "application/json" if as_json else "application/x-www-form-urlencoded", **(headers or {})})

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("location") or e.read().decode()


def requests(base: str, wanted: list[tuple[str, int, str]]) -> list[str]:
    """Each buyer opens the form, waits the real 30 seconds and sends it: a code is signed for the buyer it was given to."""
    forms = []
    for product, quantity, town in wanted:
        cookie = buyer_cookie()
        page = urllib.request.Request(f"{base}/o/001?i={product}:{quantity}&lang=en", headers=cookie)
        with urllib.request.urlopen(page, timeout=10) as r:
            hidden = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', r.read().decode()))
        forms.append((cookie, dict(hidden, name="Test Buyer", phone="+15550000009", deliver_to=town, consent="yes")))
    time.sleep(31)
    for cookie, form in forms:
        status, _ = post(base, "/api/orders", form, cookie)
        assert status == 303, status
    return [form["order_code"] for _, form in forms]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "screens" / "phone"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="silah-screens-"))
    key = secrets.token_hex(16)
    try:
        seller = json.loads((ROOT / "data" / "sellers" / "S-00.json").read_text(encoding="utf-8"))
        seller.update(order_via="silah_call", fixture=True)
        (tmp / "catalogue").mkdir()
        (tmp / "catalogue" / "S-00.json").write_text(json.dumps(seller, ensure_ascii=False), encoding="utf-8")
        (tmp / "registry.json").write_text(json.dumps({
            "stickers": {"001": "S-00"},
            "sellers": {"S-00": {"token": "s" * 32, "status": "open", "runner": "R-00"}},
            "runners": {"R-00": {"token": RUNNER_TOKEN, "status": "open"}},
        }), encoding="utf-8")
        os.environ.update(SILAH_PRIVATE_DIR=str(tmp), SILAH_REGISTRY_PATH=str(tmp / "registry.json"),
                          SILAH_AGENT_TOOL_KEY=key, SILAH_CALL_TOKEN_KEY=secrets.token_hex(16),
                          SILAH_VISITOR_KEY=secrets.token_hex(16), SILAH_EVENTS_DIR=str(tmp / "events"), SILAH_SITE="web")
        make_buyers(4)
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        proc = start_server(port)
        try:
            waiting, on_way, handed, for_runner = requests(base, [
                ("khalas-dates", 3, "abu_dhabi"), ("date-syrup", 2, "madinat_zayed"), ("fard-dates", 1, "liwa"),
                ("luqaimat", 4, "ghayathi")])
            tool = {"X-Silah-Agent-Key": key}
            token = call_token.mint("S-00", "orders")
            for code, extra in ((on_way, {}), (handed, {}), (for_runner, {"status": "changed", "quantity": 2})):
                body = {"call_token": token, "order_code": code, "status": "accepted", "she_said_yes": True, "speaking_with_seller": True,
                        "runner_wanted": True, "pickup_note": "after Asr prayer"}
                body.update(extra)
                _, first = post(base, "/api/agent/tools/set_order_status", body, tool, as_json=True)
                body["conversation"] = spoken.agreed_to(json.loads(first))
                status, text = post(base, "/api/agent/tools/set_order_status", body, tool, as_json=True)
                assert status == 200, text
            for code, steps in ((on_way, ["picked_up"]), (handed, ["picked_up", "handed_over"])):
                for step in steps:
                    post(base, f"/r/{RUNNER_TOKEN}/step", {"order_code": code, "step": step})
            shots = [
                ("form", "/o/001?i=khalas-dates:2&lang={lang}"),
                ("order-waiting", f"/o/{waiting}?lang={{lang}}"),
                ("order-on-its-way", f"/o/{on_way}?lang={{lang}}"),
                ("order-handed-over", f"/o/{handed}?lang={{lang}}"),
                ("runner", f"/r/{RUNNER_TOKEN}?lang={{lang}}"),
            ]
            n = 0
            with sync_playwright() as pw:
                browser = launch(pw)
                for width, height, scale, tag in ((390, 844, 2, "390"), (1440, 900, 1, "1440")):
                    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                                              reduced_motion="reduce")
                    page = ctx.new_page()
                    for name, route in shots:
                        for lang in ("en", "ar"):
                            page.goto(base + route.format(lang=lang), wait_until="networkidle")
                            page.screenshot(path=str(out / f"{name}-{lang}-{tag}.png"), full_page=True)
                            n += 1
                    ctx.close()
                browser.close()
        finally:
            proc.terminate()
        print(f"SCREENS OK {n} in {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"SCREENS FAIL: {type(exc).__name__}: {exc}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
