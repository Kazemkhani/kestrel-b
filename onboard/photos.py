"""Product photos: every EXIF field removed (GPS included), longest side at most
1,200 pixels, saved as JPEG under 200 KB (pack WP-15). Products only, never people:
the teammate checks that at the stall; this code cannot."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps

MAX_SIDE = 1200
MAX_BYTES = 200 * 1024


def clean_photo(src: Path, dest: Path) -> Path:
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)  # keep the picture the right way up, then drop the tags
        im = im.convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        # A fresh image holds pixels only: no EXIF, no GPS, no maker notes, no ICC profile.
        clean = Image.frombytes("RGB", im.size, im.tobytes())
    for quality in (85, 75, 65, 55, 45, 35):
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=quality, optimize=True)
        if buf.tell() < MAX_BYTES:
            break
    else:
        clean = clean.resize((clean.width // 2, clean.height // 2))
        buf = io.BytesIO()
        clean.save(buf, "JPEG", quality=60, optimize=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(buf.getvalue())
    return dest
