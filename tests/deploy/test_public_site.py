"""What the build puts on the public site: the pages and their files, never our own notes.

On 23 Dec 2026 the live site answered 200 for /shop/README.md, /console/README.md, /room/README.md and
/data/funnel.json. The build leaves them out now, and this runs the real copy step to prove it."""

from __future__ import annotations

from pathlib import Path

from scripts import build

ROOT = Path(__file__).resolve().parents[2]


def test_the_public_site_holds_no_internal_note(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "SITE", tmp_path / "site")
    build.copy_site()
    served = sorted(p.relative_to(tmp_path / "site").as_posix() for p in (tmp_path / "site").rglob("*") if p.is_file())
    assert [p for p in served if p.endswith(".md") and "/LICENSE-" not in p] == []
    assert not any(p.startswith(("data/", "console/", "room/", "vendor/")) for p in served)
    # the pages' own files and the libraries' licences are still there
    for needed in ("shop/shop.css", "shop/brand/mark.svg", "shop/vendor/LICENSE-gsap.md",
                   "shop/vendor/LICENSE-rough-notation.md", "shop/fonts/OFL-rubik.txt"):
        assert needed in served, needed


def test_no_link_in_a_public_document_points_to_a_file_that_is_gone():
    import re

    docs = [ROOT / "README.md", ROOT / "JUDGES.md", ROOT / "LIBRARIES.md", *sorted((ROOT / "docs").rglob("*.md"))]
    for doc in docs:
        for link in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", doc.read_text(encoding="utf-8")):
            if "://" not in link and not link.startswith("mailto:"):
                assert (doc.parent / link).exists(), f"{doc.relative_to(ROOT)} links to {link}"
