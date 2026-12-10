"""Make the stand-in seller's voice note and product pictures (STAND-IN, invented).

    export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only
    uv run python scripts/standin_voice.py            # voice note (one eleven_v4 call) and pictures
    uv run python scripts/standin_voice.py --pictures # pictures only, no network

Writes fixtures/inputs/voice/S-00/: script.json (the invented words), voice-note.mp3
(an ElevenLabs premade voice, never a real person's), photo-1.png to photo-3.png
(drawn by this code, not photographs). The seller, her products and her prices
are invented. Her words then go through the real pipeline: python -m onboard make.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path[0] = str(ROOT)  # not scripts/: scripts/numbers.py would shadow the standard numbers module

from onboard import providers  # noqa: E402

OUT = ROOT / "fixtures" / "inputs" / "voice" / "S-00"
# ElevenLabs premade voice "Matilda" (the platform's stock voice), listed by GET /v1/voices on 10 Dec 2026.
VOICE_ID = "XrExE9yKIg1WjnnlVkGX"
VOICE_NAME = "Matilda (ElevenLabs premade voice)"
SCRIPT_AR = (
    "السلام عليكم، هذا كشك تجريبي. عندنا تمر خلاص من مزرعة العائلة، العلبة كيلو بخمسة وثلاثين درهم. "
    "وعندنا دبس تمر، القارورة بعشرين درهم. واللقيمات نسويها على الطلب، والسعر نتفق عليه. "
    "الاستلام من الكشك، والتوصيل داخل أبوظبي بالاتفاق."
)
SCRIPT_EN = (
    "Peace be upon you, this is a stand-in stall. We have Khalas dates from the family farm, the one-kilo box "
    "for thirty-five dirhams. And we have date syrup, the bottle for twenty dirhams. And the luqaimat we make "
    "to order, and the price we agree. Collection from the stall, and delivery inside Abu Dhabi by arrangement."
)


def write_script() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    script = {
        "fixture": True,
        "note": (
            "STAND-IN: an invented seller's voice note, written by an AI session and spoken by a machine voice. "
            "No person, stall, product or price here is real. The luqaimat have no price on purpose: "
            "the pipeline must leave that price null. The Arabic is a draft for a native speaker to check."
        ),
        "text_ar": SCRIPT_AR,
        "gloss_en": SCRIPT_EN,
        "voice": VOICE_NAME,
        "model": providers.TTS_MODEL,
    }
    (OUT / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def picture(path: Path, colour: tuple, draw_item) -> None:
    im = Image.new("RGB", (900, 900), (243, 236, 222))
    d = ImageDraw.Draw(im)
    draw_item(d, colour)
    d.rectangle([0, 820, 900, 900], fill=(30, 30, 30))
    d.text((24, 842), "STAND-IN PICTURE, DRAWN BY CODE. NOT A PHOTOGRAPH.", fill=(255, 255, 255), font_size=30)
    im.save(path, "PNG")


def dates_box(d: ImageDraw.ImageDraw, colour) -> None:
    d.rounded_rectangle([140, 260, 760, 700], 30, fill=(196, 150, 92), outline=(120, 80, 40), width=8)
    for row in range(3):
        for col in range(5):
            x, y = 200 + col * 112, 320 + row * 120
            d.ellipse([x, y, x + 80, y + 104], fill=colour)


def syrup_bottle(d: ImageDraw.ImageDraw, colour) -> None:
    d.rectangle([390, 150, 510, 260], fill=(90, 60, 30))
    d.rounded_rectangle([300, 250, 600, 740], 60, fill=colour, outline=(60, 30, 10), width=8)
    d.rectangle([340, 420, 560, 560], fill=(243, 236, 222))


def luqaimat_plate(d: ImageDraw.ImageDraw, colour) -> None:
    d.ellipse([120, 260, 780, 760], fill=(250, 250, 250), outline=(180, 180, 180), width=8)
    for x, y in [(300, 400), (420, 380), (540, 410), (360, 510), (480, 520), (420, 620), (560, 560)]:
        d.ellipse([x, y, x + 90, y + 90], fill=colour)


def write_pictures() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    picture(OUT / "photo-1.png", (92, 46, 20), dates_box)
    picture(OUT / "photo-2.png", (70, 32, 12), syrup_bottle)
    picture(OUT / "photo-3.png", (214, 160, 60), luqaimat_plate)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pictures", action="store_true", help="pictures only, no network")
    args = parser.parse_args(argv)
    write_script()
    write_pictures()
    if not args.pictures:
        providers.speak(SCRIPT_AR, VOICE_ID, "ar", OUT / "voice-note.mp3")
    print(f"STANDIN VOICE OK: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
