"""Rebuild the offline zip of this pack: m3/dist/<name>-m3-pack.zip.

  python3 m3/tools/pack.py

Zips every file under m3/ except m3/dist/, with fixed timestamps and sorted names, so the zip
only changes when a file changes. Python standard library only.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

M3 = Path(__file__).resolve().parents[1]
NAME = "saqi" if (M3.parent / "phone").is_dir() else "silah"
OUT = M3 / "dist" / f"{NAME}-m3-pack.zip"
STAMP = (2026, 12, 13, 0, 0, 0)


def main() -> int:
    files = sorted(p for p in M3.rglob("*") if p.is_file() and "dist" not in p.relative_to(M3).parts
                   and "__pycache__" not in p.parts)
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            info = zipfile.ZipInfo(f"{NAME}-m3-pack/{p.relative_to(M3).as_posix()}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if p.suffix == ".py" else 0o644) << 16
            z.writestr(info, p.read_bytes())
    print(f"PACK OK {len(files)} files -> {OUT.relative_to(M3.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
