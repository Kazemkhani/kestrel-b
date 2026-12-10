"""Pre-generate the stand-in shop page read aloud, one file per visitor language.

    export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only
    uv run python scripts/listen_audio.py [--lang ar --lang en ...]

For the stand-in seller S-00 (fixtures/bundle/sellers/S-00.json), writes
web/shop/standin/S-00/listen-<lang>.mp3 with ElevenLabs eleven_v4 in a premade
voice, and listen.json with the SHA-256 of the exact words each file says
(server/shop.py listen_text). The page shows the button only while those words
are still the page's words. No call is ever made from the page.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[0] = str(ROOT)  # not scripts/: scripts/numbers.py would shadow the standard numbers module

from onboard import providers  # noqa: E402
from server import catalogue, shop  # noqa: E402

OUT = ROOT / "web" / "shop" / "standin" / "S-00"
# ElevenLabs premade voice "River" (the platform's stock voice), listed by GET /v1/voices on 10 Dec 2026.
VOICE_ID = "SAz9YHcvj6GT2YYXdXww"
VOICE_NAME = "River (ElevenLabs premade voice)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lang", action="append", choices=shop.LANGS)
    args = parser.parse_args(argv)
    seller = catalogue.standin_seller()
    path = OUT / "listen.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    manifest.update(
        {
            "fixture": True,
            "note": "STAND-IN: the stand-in shop page read aloud by a machine voice. Not a seller's voice.",
            "model": providers.TTS_MODEL,
            "voice": VOICE_NAME,
        }
    )
    langs = manifest.setdefault("languages", {})
    for lang in args.lang or shop.LANGS:
        text = shop.listen_text(seller, lang)
        name = f"listen-{lang}.mp3"
        providers.speak(text, VOICE_ID, lang, OUT / name)
        langs[lang] = {"file": name, "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(), "characters": len(text)}
        print(f"{lang}: {len(text)} characters -> {name}")
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"LISTEN OK: {len(langs)} languages in {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
