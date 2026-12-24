"""G8: a forbidden phrase in a web file fails; the same phrase in docs/RULES.md does not."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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


@pytest.mark.parametrize("name", ["JUDGES.md", "README.md", "LIBRARIES.md", "docs/proof/README.md",
                                  "docs/proof/partners/README.md", "web/shop/page.html"])
def test_everything_a_judge_reads_first_is_scanned(tmp_path, name):
    """On 23 Dec 2026 the false claims were in JUDGES.md and docs/proof/, which the gate did not read."""
    root = make_root(tmp_path)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("One line.\nThen she calls Silah and sells.\n", encoding="utf-8")
    code, out = claims(root)
    assert code == 1 and f"CLAIMS FAIL: {name}:2:" in out, out
    assert (ROOT / name).is_file() or name == "web/shop/page.html", "a renamed file would no longer be read"


@pytest.mark.parametrize("sentence", [
    "Each morning you get one short Arabic message: who asked, and for what.",
    "Stop at any time with one word on WhatsApp.",
    "A customer list that outlasts each event.",
    "Silah counts every scan and every order.",
    "She approves every word first.",
    "Nowhere else. Silah connects buyer and seller.",
    "Their confirmations, photos (faces blurred) and the location record",
    "with skills in branding, digital marketing, AI tools",
    "Prices from Aramex and FedEx, for one parcel.",
    "The phone tools are live on the deployed server.",
    "It was tested by real sellers in Liwa.",
    "The AI never makes up a price.",
    "Read numbers.py (why the AI cannot invent a price).",
    "18 of 18 simulated calls passed every check",
    "She will contact you about delivery.",
    "The stickers and the order message are live now.",
    "وكل صباح تصلك رسالة عربية قصيرة",
    "قائمة زبائن تبقى بعد كل فعالية",
])
def test_the_sentences_we_took_down_cannot_come_back(tmp_path, sentence):
    root = make_root(tmp_path)
    (root / "JUDGES.md").write_text(sentence + "\n", encoding="utf-8")
    code, out = claims(root)
    assert code == 1, sentence


def test_the_words_a_page_keeps_in_the_code_are_scanned(tmp_path):
    root = make_root(tmp_path)
    (root / "server").mkdir()
    (root / "server" / "seller.py").write_text('WORDS = "Each morning you get one short message"\n', encoding="utf-8")
    code, out = claims(root)
    assert code == 1 and "CLAIMS FAIL: server/seller.py:1:" in out


def test_the_open_steps_of_the_phone_route_are_all_named():
    """A judge must not think a save permission is the last step. Take one out here only when it is done."""
    text = (ROOT / "JUDGES.md").read_text(encoding="utf-8")
    status = text.split("PHONE STATUS")[1].split("\n\n")[0]
    # Done on 24 December 2026: saving records, translation, and the agent's new instructions (docs/DEPLOY.md).
    for step in ("no phone number yet", "start each call by hand", "no phone rang"):
        assert step in status, step
    assert "No printed sticker opens a shop yet" in text


def test_the_true_position_of_the_phone_service_stands_in_one_place():
    """JUDGES.md section 1 is the one paragraph to change after a rehearsal passes on the live service."""
    text = (ROOT / "JUDGES.md").read_text(encoding="utf-8")
    assert text.count("PHONE STATUS") == 1 and text.count("no phone number yet") == 1
    after = text.split("PHONE STATUS")[1].split("\n\n")[0]
    assert "rehearsed" in after and "our own test seller" in after and "No real seller has been called yet" in after
