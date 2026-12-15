"""The real funnel, from the server's events: what Silah can prove, per seller and in total.

    uv run python -m funnel.live                  # print the funnel (events from var/events/, or the bucket)
    uv run python -m funnel.live --json out.json  # also write it as JSON (counts only, never a visitor id)

Reads every event the server wrote (server/events.py: var/events/ on a laptop, gs://$SILAH_EVENTS_BUCKET
online), keeps the evidence period (from 12 December 2026), and counts with the same rules as the stand-in
(funnel.standin.count_funnel: team devices left out, a tap is never an order, an enquiry is an order code the
seller confirmed, an order is one she marked sold). Stand-in events (sticker 000) and the hall demo
(stickers 090 to 099) are left out and reported apart. Every number is "measured": counted from what
visitors and sellers did, not estimated.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from funnel.standin import count_funnel
from server import events, registry

PERIOD_FROM = "2026-12-12"
SOURCE = "counted by funnel.live from the Silah server's events, from 12 December 2026"


def is_demo(sticker: str) -> bool:
    return sticker.isdigit() and 90 <= int(sticker) <= 99


def measured(obj):
    """Turn every number object from count_funnel into a measured one with this module's source."""
    if isinstance(obj, dict):
        if {"value", "unit", "kind"} <= set(obj):
            return {"value": obj["value"], "unit": obj["unit"], "kind": "measured", "source": SOURCE}
        return {k: measured(v) for k, v in obj.items()}
    return obj


def stickers_placed() -> dict[str, int]:
    placed: dict[str, int] = {}
    try:
        for sticker, code in registry._registry().get("stickers", {}).items():
            if sticker != "000" and not is_demo(sticker):
                placed[code] = placed.get(code, 0) + 1
    except registry.RegistryUnavailable:
        pass
    return placed


def build(all_events: list[dict], placed: dict[str, int]) -> dict:
    in_period = [e for e in all_events if e["ts"][:10] >= PERIOD_FROM]
    real = [e for e in in_period if not e["fixture"] and e["sticker"] != "000" and not is_demo(e["sticker"])]
    funnel = measured(count_funnel(real, placed, include_fixture=False))
    funnel["left_out"] = {
        "stand_in_events": sum(1 for e in in_period if e["fixture"] or e["sticker"] == "000"),
        "hall_demo_events": sum(1 for e in in_period if is_demo(e["sticker"])),
        "before_the_evidence_period": len(all_events) - len(in_period),
    }
    funnel["period_from"] = PERIOD_FROM
    return funnel


def lines(funnel: dict) -> list[str]:
    def v(block, key):
        return block[key]["value"]

    out = []
    for name, block in [("TOTAL", funnel["total"]), *sorted(funnel["by_seller"].items())]:
        out.append(
            f"{name}: stickers {v(block, 'stickers_placed')}, scans {v(block, 'unique_scans')}, "
            f"taps {v(block, 'order_taps')}, enquiries confirmed {v(block, 'enquiries_confirmed')}, "
            f"orders confirmed {v(block, 'orders_confirmed')}, after-24h enquiries {v(block, 'after_24h_enquiries_confirmed')}"
        )
    team = funnel["excluded"]["team_device_events"]["value"]
    left = funnel["left_out"]
    out.append(f"left out: team devices {team}, stand-in {left['stand_in_events']}, hall demo {left['hall_demo_events']}, "
               f"before {PERIOD_FROM} {left['before_the_evidence_period']}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", type=Path, help="also write the funnel to this file")
    args = ap.parse_args(argv)
    funnel = build(events.all_events(), stickers_placed())
    for line in lines(funnel):
        print(line)
    if args.json:
        args.json.write_text(json.dumps(funnel, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
