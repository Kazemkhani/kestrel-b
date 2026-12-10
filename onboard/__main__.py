"""Voice to shop, from the command line.

    uv run python -m onboard make --seller S-01 --audio note.m4a --photo a.jpg --photo b.jpg \\
        --market-en "Al Dhafra traditional market" --market-ar "..." --town "..." --stall-kind dates \\
        [--voice-playable] [--consent-tier 2]
        -> transcribes, drafts, checks, translates; saves var/onboard/S-01/; prints the Arabic
           read-back and its hash. Nothing is published.

    uv run python -m onboard readback --seller S-01
        -> prints the read-back again (Arabic first, then the English gloss for the teammate)

    uv run python -m onboard approve --seller S-01 --sha <hash> --approve
        -> only after the seller heard the read-back and said yes: publishes to the live
           catalogue (private/catalogue/ on a laptop, the private bucket when deployed).
           Without --approve, or with another hash, it refuses and exits 2.

Real calls need ELEVENLABS_API_KEY in this shell (from the Keychain) and gcloud
Application Default Credentials. --replay <file> plays recorded model outputs
instead (no network); --record <file> keeps the outputs of a real run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from onboard import pipeline, providers

ROOT = Path(__file__).resolve().parent.parent
UAE = timezone(timedelta(hours=4))


def work_dir(args) -> Path:
    return Path(args.work) if args.work else ROOT / "var" / "onboard" / args.seller


def models_for(args):
    if args.replay:
        return providers.Replay(json.loads(Path(args.replay).read_text(encoding="utf-8")))
    live = providers.Live()
    return providers.Recorder(live) if args.record else live


def cmd_make(args) -> int:
    models = models_for(args)
    stall_name = {"ar": args.stall_name_ar} if args.stall_name_ar else None
    draft = pipeline.make_draft(
        seller_code=args.seller,
        audio_path=Path(args.audio),
        photo_paths=[Path(p) for p in args.photo or []],
        models=models,
        market={"name_en": args.market_en, "name_ar": args.market_ar, "town": args.town},
        stall_kind=args.stall_kind,
        date=args.date or datetime.now(UAE).date().isoformat(),
        work_dir=work_dir(args),
        voice_playable=args.voice_playable,
        consent_tier=args.consent_tier,
        standin=args.standin,
        stall_name=stall_name,
        publish_transcript=args.publish_transcript,
    )
    pipeline.save_draft(draft, work_dir(args))
    if args.record:
        Path(args.record).parent.mkdir(parents=True, exist_ok=True)
        Path(args.record).write_text(json.dumps(models.record, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print_readback(draft)
    print(f"DRAFT OK: {args.seller}, {len(draft['products'])} products, {len(draft['flags'])} flags. Not published.")
    return 0


def print_readback(draft: dict) -> None:
    print(draft["read_back_ar"])
    print()
    print(draft["read_back_en"])
    if draft["flags"]:
        print()
        print("Check with the seller:")
        for flag in draft["flags"]:
            print(f"- {flag}")
    print()
    print(f"read-back sha256: {draft['read_back_sha256']}")


def cmd_readback(args) -> int:
    print_readback(pipeline.load_draft(work_dir(args)))
    return 0


def cmd_approve(args) -> int:
    draft = pipeline.load_draft(work_dir(args))
    when = args.when or datetime.now(UAE).replace(microsecond=0).isoformat()
    try:
        if args.out:  # the committed stand-in: written where funnel.standin reads it, media beside the shop
            entry = pipeline.approve(draft, approve=args.approve, sha=args.sha, when=when, media_base=args.media_base)
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(json.dumps(entry, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            if args.media_out:
                media_out = Path(args.media_out)
                media_out.mkdir(parents=True, exist_ok=True)
                for name in pipeline.published_files(draft):  # only what the entry names
                    shutil.copyfile(work_dir(args) / "media" / name, media_out / name)
        else:
            entry = pipeline.publish(
                draft, approve=args.approve, sha=args.sha, private_dir=ROOT / "private", work_dir=work_dir(args), when=when
            )
    except pipeline.NotApproved as exc:
        print(f"NOT PUBLISHED: {exc}")
        return 2
    print(f"PUBLISHED: {entry['seller_code']} with {len(entry['products'])} products (approved {when})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="onboard", description="Voice to shop")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("make", "readback", "approve"):
        p = sub.add_parser(name)
        p.add_argument("--seller", required=True)
        p.add_argument("--work", help="draft folder (default var/onboard/<seller>)")
    make = sub.choices["make"]
    make.add_argument("--audio", required=True)
    make.add_argument("--photo", action="append", help="up to six, in the order she names the products")
    make.add_argument("--market-en", required=True)
    make.add_argument("--market-ar", required=True)
    make.add_argument("--town", required=True)
    make.add_argument("--stall-kind", required=True, choices=["dates", "food", "craft", "other"])
    make.add_argument("--stall-name-ar")
    make.add_argument("--voice-playable", action="store_true", help="she agreed that visitors may hear her voice")
    make.add_argument("--consent-tier", type=int)
    make.add_argument("--standin", action="store_true", help="an invented seller: prices labelled STAND-IN")
    make.add_argument("--publish-transcript", action="store_true", help="publish her full transcript (the invented stand-in only)")
    make.add_argument("--date")
    make.add_argument("--record")
    make.add_argument("--replay")
    approve = sub.choices["approve"]
    approve.add_argument("--sha", required=True, help="the read-back hash printed by make")
    approve.add_argument("--approve", action="store_true", help="the seller heard the read-back and said yes")
    approve.add_argument("--when")
    approve.add_argument("--out", help="write the entry here instead of the live catalogue (the stand-in)")
    approve.add_argument("--media-base", help="path of her media on the site, with --out")
    approve.add_argument("--media-out", help="copy her media here, with --out")
    args = parser.parse_args(argv)
    try:
        return {"make": cmd_make, "readback": cmd_readback, "approve": cmd_approve}[args.cmd](args)
    except FileNotFoundError as exc:
        print(f"ONBOARD FAILED: no such file ({Path(exc.filename or '').name}); for approve and readback, run make first")
        return 1
    except (pipeline.OnboardError, providers.ProviderError, providers.SpendCapReached) as exc:
        print(f"ONBOARD FAILED: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
