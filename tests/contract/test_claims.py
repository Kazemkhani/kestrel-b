"""G8: a forbidden phrase in a web file fails; the same phrase in docs/RULES.md does not."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def claims(root):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "claims.py"), "--root", str(root)],
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout


def make_root(tmp_path):
    (tmp_path / "docs").mkdir()
    shutil.copyfile(ROOT / "docs" / "RULES.md", tmp_path / "docs" / "RULES.md")
    (tmp_path / "web").mkdir()
    return tmp_path


def test_rules_file_itself_is_not_scanned(tmp_path):
    root = make_root(tmp_path)
    assert "salinity map" in (root / "docs" / "RULES.md").read_text(encoding="utf-8")
    code, out = claims(root)
    assert code == 0, out
    assert out.strip().splitlines()[-1] == "CLAIMS OK"


def test_forbidden_phrase_in_web_fails(tmp_path):
    root = make_root(tmp_path)
    (root / "web" / "page.html").write_text("<p>Our salinity map of Liwa</p>\n", encoding="utf-8")
    code, out = claims(root)
    assert code == 1
    assert "CLAIMS FAIL: web/page.html:1:" in out


def test_review_phrase_is_listed_but_passes(tmp_path):
    root = make_root(tmp_path)
    (root / "web" / "page.html").write_text("<p>Not a marketplace.</p>\n", encoding="utf-8")
    code, out = claims(root)
    assert code == 0
    assert "CLAIMS REVIEW: web/page.html:1:" in out


def test_vendor_is_not_scanned(tmp_path):
    root = make_root(tmp_path)
    (root / "web" / "vendor").mkdir()
    (root / "web" / "vendor" / "lib.js").write_text("// guaranteed\n", encoding="utf-8")
    code, out = claims(root)
    assert code == 0, out
