"""End to end on stand-ins: a seller line call builds her shop, she approves, a buyer orders on the form, her
orders call reads it, her spoken answer sets the status, runner R-00 picks it up and hands it over, and the
buyer's page shows each step. SIMULATED: no real person, no phone call.

Usage: uv run python scripts/e2e_phone.py [--out docs/screens/phone/e2e]

- The tool calls are the ones the live ElevenLabs agent made in its simulated persona calls (var/silah-persona-runs/,
  m3/tools/personas.py): create_draft_shop from p1_liwa_dates_shop, set_order_status from p2a_only_two ("only 2,
  a runner after Asr"), sent here to a local server with a freshly minted call token, as the deployed service
  will receive them once main is deployed. Without those runs it falls back to the scripted words.
- Rehearsal seller S-90 on sticker 090, runner R-00, a fictional 555 buyer, all in a temporary folder deleted at
  the end. The buyer waits the real 30 seconds (signed cookie and shop view) before sending.
- Translation uses the live model (Gemini on Vertex, about USD 0.03 a shop, logged in var/costs/).
- Pictures at 390 x 844 (device scale 2) into --out. Last line: "E2E OK <n> steps" or "E2E FAIL: <reason>".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import string
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from browser import launch  # noqa: E402
from smoke import free_port, start_server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "m3" / "tools"))
from tests import spoken  # noqa: E402
RUNS = ROOT / "var" / "silah-persona-runs"
RUNNER_TOKEN = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
BUYER = {"name": "Test Buyer", "phone": "+15550000009"}  # fictional


def post(base: str, path: str, data: dict, headers: dict, _json: bool = True) -> tuple[int, str]:
    """A tool call as the agent's webhook sends it (JSON, the agent key). Live translation can take 30 seconds."""
    req = urllib.request.Request(base + path, data=json.dumps(data).encode(), method="POST",
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def agent_args(pid: str, tool: str) -> tuple[dict | None, str]:
    """The arguments the live agent sent to this tool in the newest passing simulated run of this persona."""
    summary = json.loads((RUNS / "summary.json").read_text(encoding="utf-8")) if (RUNS / "summary.json").is_file() else {}
    keys = sorted((k for k, v in summary.items() if k.split(".")[0] == pid and v.get("passed")
                   and v.get("llm", "agent default") == "agent default"),
                  key=lambda k: (RUNS / f"{k}.json").stat().st_mtime if (RUNS / f"{k}.json").is_file() else 0)
    for key in reversed(keys):
        run = json.loads((RUNS / f"{key}.json").read_text(encoding="utf-8"))
        for t in run.get("agent_responses") or []:
            for tc in t.get("tool_calls") or []:
                if tc.get("tool_name") == tool:
                    return json.loads(tc.get("params_as_json") or "{}"), key
    return None, "scripted"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "screens" / "phone" / "e2e"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="silah-e2e-"))
    key = secrets.token_hex(16)
    log: list[dict] = []

    def step(name: str, ok: bool, detail: str = "") -> None:
        log.append({"step": name, "ok": bool(ok), "detail": detail})
        print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
        if not ok:
            raise AssertionError(name)

    try:
        (tmp / "registry.json").write_text(json.dumps({
            "stickers": {"090": "S-90"},
            "sellers": {"S-90": {"token": "s" * 32, "status": "open", "runner": "R-00",
                                 "market": {"name_ar": "سوق ليوا", "name_en": "Liwa market", "town": "liwa"}}},
            "runners": {"R-00": {"token": RUNNER_TOKEN, "status": "open"}},
        }), encoding="utf-8")
        os.environ.update(SILAH_PRIVATE_DIR=str(tmp), SILAH_REGISTRY_PATH=str(tmp / "registry.json"),
                          SILAH_AGENT_TOOL_KEY=key, SILAH_CALL_TOKEN_KEY=secrets.token_hex(16),
                          SILAH_VISITOR_KEY=secrets.token_hex(16), SILAH_EVENTS_DIR=str(tmp / "events"), SILAH_SITE="web")
        from server import call_token

        port = free_port()
        base = f"http://127.0.0.1:{port}"
        proc = start_server(port)
        tool = {"X-Silah-Agent-Key": key}
        try:
            # 1. The call builds a draft shop from her words (the agent's own arguments).
            import personas

            draft_args, source = agent_args("p1_liwa_dates_shop", "create_draft_shop")
            draft_args = draft_args or dict(personas.MOCK_SHOP["p1_liwa_dates_shop"])
            shop_tok = call_token.mint("S-90", "shop")
            status, text = post(base, "/api/agent/tools/create_draft_shop", dict(draft_args, call_token=shop_tok), tool, True)
            draft = json.loads(text)
            step("call makes a draft shop", status == 200 and draft.get("ok"),
                 f"from {source}; {draft.get('products_heard')} products; ask_price_for={draft.get('ask_price_for')}; "
                 f"languages={len(draft.get('languages') or [])}")
            step("read-back holds only her prices", all(p in draft["read_back"] for p in ("٢٠", "١٥")),
                 "٢٠ and ١٥ dirhams in the Arabic read-back")
            # 2. She says yes to the read-back she heard.
            status, text = post(base, "/api/agent/tools/publish_shop", {"call_token": shop_tok, "seller_said_yes": True,
                                                                          "read_back_sha256": draft["read_back_sha256"]}, tool, True)
            pub = json.loads(text)
            step("her yes publishes the shop", status == 200 and pub.get("shop_pages") == ["/s/090"],
                 f"{pub.get('shop_pages')} in {len(pub.get('languages') or [])} languages, order_via={pub.get('order_via')}")
            seller = json.loads((tmp / "catalogue" / "S-90.json").read_text(encoding="utf-8"))
            product = next(p for p in seller["products"] if p["product_id"].startswith("khalas"))
            n = 0
            with sync_playwright() as pw:
                browser = launch(pw)
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                          reduced_motion="reduce")
                page = ctx.new_page()

                def shot(name: str) -> None:
                    nonlocal n
                    n += 1
                    page.screenshot(path=str(out / f"{n:02d}-{name}.png"), full_page=True)

                page.goto(f"{base}/s/090?lang=ar", wait_until="networkidle")
                step("shop page in Arabic", "٢٠" in page.inner_text("body") or "20" in page.inner_text("body"))
                shot("shop-ar")
                # 3. A buyer opens the shop, waits the real 30 seconds, and sends a request on the form.
                page.goto(f"{base}/s/090?lang=en", wait_until="networkidle")
                page.locator(f"[data-id='{product['product_id']}'] .plus").click(click_count=3)
                step("shop page in English with Order (not WhatsApp)",
                     page.locator(".bar-go").inner_text().strip() == "Order")
                shot("shop-en")
                time.sleep(31)
                page.locator("[data-test=order-button]").click()
                page.wait_for_selector("[data-test=order-request-form]")
                page.fill("#name", BUYER["name"])
                page.fill("#phone", BUYER["phone"])
                page.select_option("#town", "abu_dhabi")
                page.check("#consent")
                shot("form-filled")
                page.locator("[data-test=send-request]").click()
                page.wait_for_selector("[data-test=order-status]")
                code = page.locator("[data-test=order-code]").inner_text().strip()
                step("buyer's request stored, waiting", page.get_attribute("[data-test=order-status]", "data-stage") == "waiting",
                     f"order code {code}")
                shot("order-waiting")
                # 4. Her orders call reads it, with no buyer detail.
                orders_tok = call_token.mint("S-90", "orders")
                with urllib.request.urlopen(urllib.request.Request(
                        f"{base}/api/agent/tools/get_seller_orders?lang=ar&call_token={orders_tok}", headers=tool)) as r:
                    listing = json.loads(r.read())
                said = listing["orders"][0]["say_this"] if listing.get("orders") else ""
                step("orders call reads the request", listing.get("count") == 1 and "٣٥" in said
                     and "Test Buyer" not in json.dumps(listing) and "555" not in json.dumps(listing), said)
                # 5. Her spoken answer (the agent's own arguments from the 'only 2' persona) sets the status.
                answer, source = agent_args("p2a_only_two", "set_order_status")
                answer = answer or {"status": "changed", "quantity": 2, "she_said_yes": True, "speaking_with_seller": True,
                                    "runner_wanted": True, "pickup_note": "بعد العصر"}
                sent = dict(answer, order_code=code, call_token=orders_tok)
                _, first = post(base, "/api/agent/tools/set_order_status", sent, tool, True)
                step("nothing is saved before a read-back", json.loads(first).get("saved") is False, json.loads(first).get("say_this_ar", ""))
                status, text = post(base, "/api/agent/tools/set_order_status",
                                    dict(sent, conversation=spoken.agreed_to(json.loads(first))), tool, True)
                res = json.loads(text)
                step("her answer sets the status", status == 200 and res.get("status") == answer["status"],
                     f"from {source}: {answer['status']} {answer.get('quantity', '')}, runner={res.get('runner_assigned')}")
                page.goto(f"{base}/o/{code}?lang=en", wait_until="networkidle")
                step("buyer page shows her answer", "2 of your 3" in page.inner_text("body"),
                     page.locator("[data-test=status-heading]").inner_text())
                shot("order-seller-answered")
                # 6. Runner R-00 picks it up and hands it over; the buyer's page shows each step.
                page.goto(f"{base}/r/{RUNNER_TOKEN}?lang=en", wait_until="networkidle")
                step("runner sees the pickup", page.locator(f"[data-test=pickup][data-code='{code}']").count() == 1)
                shot("runner-pickup")
                page.locator(f"[data-test=pickup][data-code='{code}'] [data-test=picked-up]").click()
                page.wait_for_load_state("networkidle")
                shot("runner-picked-up")
                page.goto(f"{base}/o/{code}?lang=en", wait_until="networkidle")
                stage = page.get_attribute("[data-test=order-status]", "data-stage")
                step("buyer page: on its way", stage in ("on_its_way", "picked_up"), f"stage {stage}")
                shot("order-on-its-way")
                page.goto(f"{base}/r/{RUNNER_TOKEN}?lang=en", wait_until="networkidle")
                page.locator(f"[data-test=pickup][data-code='{code}'] [data-test=handed-over]").click()
                page.wait_for_load_state("networkidle")
                shot("runner-handed-over")
                page.goto(f"{base}/o/{code}?lang=en", wait_until="networkidle")
                stage = page.get_attribute("[data-test=order-status]", "data-stage")
                step("buyer page: handed over", stage == "handed_over", f"stage {stage}")
                shot("order-handed-over")
                page.goto(f"{base}/o/{code}?lang=ar", wait_until="networkidle")
                shot("order-handed-over-ar")
                ctx.close()
                browser.close()
        finally:
            proc.terminate()
        (ROOT / "var" / "e2e-phone").mkdir(parents=True, exist_ok=True)
        (ROOT / "var" / "e2e-phone" / "log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"E2E OK {len(log)} steps, {n} pictures in {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"E2E FAIL: {type(exc).__name__}: {exc}")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
