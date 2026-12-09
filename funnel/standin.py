"""Write the Silah stand-in bundle from the invented inputs in fixtures/inputs/.

    uv run python -m funnel.standin --out fixtures/bundle --install

Deterministic: sorted keys, fixed order, no clock and no random numbers, so
two runs give byte-identical files (gate G4). With --install the bundle is
also copied into data/, but only if data/meta.json is absent or says
"fixture": true; a real bundle is never overwritten.

The funnel counts come from count_funnel(), a plain function over the
invented events. WP-14 replaces it with the real funnel builder; until then
every count is a number object of kind "simulated", labelled as stand-in.
The Arabic morning line is a draft for a native Arabic speaker to check.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUTS = ROOT / "fixtures" / "inputs"
DATA = ROOT / "data"

EVENTS_SOURCE = "counted by funnel.standin from the invented events in fixtures/inputs/events.json"
STANDIN_ASSUMPTION = "stand-in: invented events, not a result; WP-14 replaces this count with the real funnel"
PRICE_SOURCE = "STAND-IN: invented, not stated by any seller"
PRICE_ASSUMPTION = "an invented price for the stand-in seller S-00, so the page can be built before any real seller is onboarded"
AFTER_HOURS = 24
ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def count(value, unit, source=EVENTS_SOURCE, assumption=STANDIN_ASSUMPTION) -> dict:
    return {"value": value, "unit": unit, "kind": "simulated", "source": source, "assumption": assumption}


def load(name: str) -> dict:
    return json.loads((INPUTS / name).read_text(encoding="utf-8"))


def parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def count_funnel(events: list[dict], placed: dict[str, int], include_fixture: bool = True) -> dict:
    """Funnel counts per seller and in total from a list of events.

    Rules (pack 04-PRODUCT-SILAH.md and 14-WORDS-AND-CLAIMS.md):
    - team-device events are excluded from every count;
    - a scan is unique per visitor id; a scan with no visitor id counts once each;
    - a tap is never an order; an enquiry is an order code the seller confirmed
      (received, answered or sold); an order is an order code she marked sold;
    - an after-24h tap is a tap more than 24 hours after that visitor's first
      scan; taps with no visitor id cannot be joined and are never after-24h.
    """
    kept, team = [], 0
    for e in events:
        if e["team_device"]:
            team += 1
        elif e["fixture"] and not include_fixture:
            continue
        else:
            kept.append(e)
    fixture_excluded = 0 if include_fixture else sum(1 for e in events if e["fixture"] and not e["team_device"])

    first_scan: dict[tuple[str, str], datetime] = {}
    for e in sorted(kept, key=lambda e: e["ts"]):
        if e["type"] == "scan" and e["visitor"] is not None:
            first_scan.setdefault((e["seller_code"], e["visitor"]), parse_ts(e["ts"]))

    sellers = sorted({e["seller_code"] for e in kept} | set(placed))
    raw = {s: defaultdict(set) for s in sellers}
    for i, e in enumerate(kept):
        r = raw[e["seller_code"]]
        who = e["visitor"] if e["visitor"] is not None else f"no-id-{i}"
        if e["type"] == "scan":
            r["scans"].add(who)
        elif e["type"] == "lang" and e["lang"]:
            r[f"lang:{e['lang']}"].add(who)
        elif e["type"] == "tap":
            r["taps"].add(e["order_code"])
            first = first_scan.get((e["seller_code"], e["visitor"])) if e["visitor"] else None
            if first is not None and parse_ts(e["ts"]) - first > timedelta(hours=AFTER_HOURS):
                r["after_24h_taps"].add(e["order_code"])
        elif e["type"] == "confirm":
            r["confirmed"].add(e["order_code"])
            if e["confirm"] == "sold":
                r["sold"].add(e["order_code"])

    def block(r: dict, stickers: int) -> dict:
        langs = sorted(k.split(":", 1)[1] for k in r if k.startswith("lang:"))
        enquiries = r["confirmed"] & r["taps"]
        return {
            "stickers_placed": count(stickers, "stickers", "counted by funnel.standin from fixtures/inputs/stickers.json"),
            "unique_scans": count(len(r["scans"]), "visitors"),
            "languages_chosen": {lang: count(len(r[f"lang:{lang}"]), "visitors") for lang in langs},
            "order_taps": count(len(r["taps"]), "taps"),
            "enquiries_confirmed": count(len(enquiries), "enquiries"),
            "orders_confirmed": count(len(r["sold"] & r["taps"]), "orders"),
            "after_24h_taps": count(len(r["after_24h_taps"]), "taps"),
            "after_24h_enquiries_confirmed": count(len(r["after_24h_taps"] & enquiries), "enquiries"),
            "taps_not_counted": count(
                0,
                "taps",
                "funnel.standin: the invented events record no tap refused by a rate limit",
            ),
            "taps_not_counted_by_reason": {},
        }

    total_raw: dict = defaultdict(set)
    for s in sellers:
        for key, values in raw[s].items():
            total_raw[key] |= {(s, v) for v in values}
    return {
        "by_seller": {s: block(raw[s], placed.get(s, 0)) for s in sellers},
        "total": block(total_raw, sum(placed.values())),
        "excluded": {
            "team_device_events": count(team, "events"),
            "fixture_events": count(fixture_excluded, "events"),
        },
    }


def arcs(events: list[dict], sellers: list[str]) -> dict:
    taps: dict[tuple[str, str], set] = defaultdict(set)
    for i, e in enumerate(events):
        if e["team_device"] or e["type"] != "emirate" or not e["emirate"]:
            continue
        taps[(e["seller_code"], e["emirate"])].add(e["visitor"] or f"no-id-{i}")
    return {
        "stalls": [
            {"seller_code": s, "point": None, "point_why_missing": "stand-in seller: no real stall location"}
            for s in sellers
        ],
        "arcs": [
            {
                "seller_code": s,
                "to_emirate": emirate,
                "to_point": None,
                "to_point_why_missing": "emirate points from Natural Earth are added by WP-17 after its terms are read",
                "count": count(len(who), "visitors"),
                "kind": "simulated",
                "source": "visitor tapped their emirate",
            }
            for (s, emirate), who in sorted(taps.items())
        ],
    }


def times_ar(n: int) -> str:
    """Arabic phrase for "n times". Draft: a native Arabic speaker checks it."""
    if n == 1:
        return "مرة واحدة"
    if n == 2:
        return "مرتين"
    digits = str(n).translate(ARABIC_DIGITS)
    return f"{digits} مرات" if n <= 10 else f"{digits} مرة"


def morning(events: list[dict], seller: str, date: str) -> dict:
    end = datetime.fromisoformat(f"{date}T07:00:00+04:00")
    start = end - timedelta(days=1)
    taps = [
        e
        for e in events
        if not e["team_device"]
        and e["seller_code"] == seller
        and e["type"] == "tap"
        and start <= parse_ts(e["ts"]) < end
    ]
    confirmed = {e["order_code"] for e in events if e["type"] == "confirm" and parse_ts(e["ts"]) < end}
    waiting = sorted(e["order_code"].split("-", 1)[1] for e in taps if e["order_code"] not in confirmed)
    n = len(taps)
    if n == 0:
        text_ar = "صباح الخير. لا طلبات جديدة منذ أمس. الملصقات تعمل، وسنرسل لك أي جديد غداً."
        text_en = "Good morning. No new orders since yesterday. The stickers are working, and we will send you anything new tomorrow."
    else:
        text_ar = f"صباح الخير. منذ أمس ضُغط زر الطلب {times_ar(n)}."
        text_en = f"Good morning. Since yesterday, Order was pressed {n} {'time' if n == 1 else 'times'}."
        if waiting:
            text_ar += " رموز لم يُؤكَّد وصولها بعد: " + "، ".join(waiting) + "."
            text_en += " Codes not yet confirmed as received: " + ", ".join(waiting) + "."
    window = f"taps from {start.isoformat()} to {end.isoformat()}"
    return {
        "seller_code": seller,
        "date": date,
        "counts_used": {
            "order_taps": count(n, "taps", f"{EVENTS_SOURCE}, {window}"),
            "waiting_codes": count(len(waiting), "order codes", f"{EVENTS_SOURCE}, {window}"),
        },
        "text_ar": text_ar,
        "text_en": text_en,
        "text_note": "Draft Arabic: a native Arabic speaker checks the template before any line is sent.",
        "audio": None,
        "text_checked_by_role": None,
    }


def build() -> dict[str, dict]:
    """Return the bundle as {relative path: JSON object}."""
    run = load("run.json")
    seller_in = load("seller-S-00.json")
    bindings = load("stickers.json")["bindings"]
    events = load("events.json")["events"]
    code = seller_in["seller_code"]

    by_number = {b["number"]: b for b in bindings}
    stickers = []
    for n in range(1, 61):
        number = f"{n:03d}"
        b = by_number.get(number)
        stickers.append(
            {
                "number": number,
                "seller_code": b["seller_code"] if b else None,
                "bound_at": b["bound_at"] if b else None,
                "placement": b["placement"] if b else "spare",
            }
        )
    placed: dict[str, int] = defaultdict(int)
    for b in bindings:
        placed[b["seller_code"]] += 1

    products = []
    for p in seller_in["products"]:
        products.append(
            {
                "product_id": p["product_id"],
                "names": p["names"],
                "unit_label": p["unit_label"],
                "photo": p["photo"],
                "price": {
                    "value": float(p["price_aed"]),
                    "unit": "AED",
                    "kind": "simulated",
                    "source": PRICE_SOURCE,
                    "assumption": PRICE_ASSUMPTION,
                },
            }
        )
    seller = {
        key: seller_in[key]
        for key in (
            "seller_code",
            "stall_name",
            "market",
            "stall_kind",
            "intro_ar",
            "intro_en",
            "delivery",
            "consent_tier",
            "voice_playable",
            "voice_note",
            "status",
        )
    }
    seller.update(
        {
            "products": products,
            "machine_translated_languages": [],
            "arabic_checked_by_role": None,
            "stickers": sorted(b["number"] for b in bindings if b["seller_code"] == code),
        }
    )

    funnel = count_funnel(events, dict(placed))
    funnel["period"] = run["period"]
    total = funnel["total"]
    bundle = {
        "meta.json": {
            "contract_version": "1",
            "product": "silah",
            "built_at": run["built_at"],
            "commit": "stand-in",
            "period": run["period"],
            "sources": [],
            "languages": run["languages"],
            "note": "STAND-IN DATA, NOT A RESULT. Made by funnel.standin from invented inputs.",
        },
        f"sellers/{code}.json": seller,
        "stickers.json": {"stickers": stickers},
        "funnel.json": funnel,
        "arcs.json": arcs(events, sorted(placed)),
        "summary.json": {
            "headline": [
                {
                    "id": "after_24h_enquiries_confirmed",
                    "number": total["after_24h_enquiries_confirmed"],
                    "points_to": "funnel.json#/total/after_24h_enquiries_confirmed",
                },
                {
                    "id": "enquiries_confirmed",
                    "number": total["enquiries_confirmed"],
                    "points_to": "funnel.json#/total/enquiries_confirmed",
                },
                {"id": "order_taps", "number": total["order_taps"], "points_to": "funnel.json#/total/order_taps"},
            ]
        },
    }
    for date in run["morning_dates"]:
        bundle[f"morning/{code}/{date}.json"] = morning(events, code, date)
    for data in bundle.values():
        data["fixture"] = True
    return bundle


def write_bundle(bundle: dict[str, dict], out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    for rel, data in sorted(bundle.items()):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def install(bundle_dir: Path, data_dir: Path) -> bool:
    """Copy the stand-in into data_dir unless data_dir holds a real bundle."""
    meta = data_dir / "meta.json"
    if meta.is_file():
        try:
            if json.loads(meta.read_text(encoding="utf-8")).get("fixture") is not True:
                return False
        except ValueError:
            return False
    for path in sorted(bundle_dir.rglob("*.json")):
        target = data_dir / path.relative_to(bundle_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "fixtures" / "bundle"))
    parser.add_argument("--install", action="store_true", help="also copy into data/ unless data/ is real")
    args = parser.parse_args(argv)
    out = Path(args.out)
    bundle = build()
    write_bundle(bundle, out)
    print(f"STANDIN OK: {len(bundle)} files in {args.out}, fixture=true")
    if args.install:
        if install(out, DATA):
            print("INSTALLED into data/ (fixture=true)")
        else:
            print("NOT INSTALLED: data/meta.json says fixture false; a real bundle is never overwritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
