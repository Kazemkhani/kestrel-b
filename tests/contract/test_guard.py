"""Self-test of scripts/guard.py.

Copies a small clean tree into a temporary folder, initialises git there,
plants one bad file at a time, and checks that the guard fails on each and
passes once it is removed. The real repository is never touched. Every bad
value is built here at run time, so no committed file holds one.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "scripts" / "guard.py"

KEY_HEADER = "-----BEGIN " + "PRIVATE KEY-----\nabc\n-----END " + "PRIVATE KEY-----\n"
REAL_LOOKING = "9715" + "01234567"
SPACED_MOBILE = "+971 5" + "0 123 4567"
API_KEY = "AI" + "za" + "B" * 35
ELEVENLABS_KEY = "s" + "k_" + "0123456789abcdef" * 3
SERVICE_ACCOUNT = '{"type": "service_account", "private' + '_key": "x", "client' + '_email": "a@b.iam"}'


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def guard(repo):
    result = subprocess.run(
        [sys.executable, str(repo / "scripts" / "guard.py")],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout


@pytest.fixture()
def repo(tmp_path):
    repo = tmp_path / "clean"
    (repo / "scripts").mkdir(parents=True)
    shutil.copyfile(GUARD, repo / "scripts" / "guard.py")
    (repo / "README.md").write_text("A clean tree. Placeholder 971000000000 is allowed.\n")
    (repo / ".gitignore").write_text("private/\nvar/\n.env\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "README.md", ".gitignore", "scripts/guard.py")
    return repo


def test_clean_tree_passes(repo):
    code, out = guard(repo)
    assert code == 0, out
    assert out.strip().splitlines()[-1] == "GUARD OK"


@pytest.mark.parametrize(
    "rel,content,reason",
    [
        ("notes/key.txt", KEY_HEADER, "private key"),
        ("web/page.html", f"<p>call {REAL_LOOKING}</p>", "phone"),
        ("web/page2.html", f"<p>call {SPACED_MOBILE}</p>", "phone"),
        ("server/config.py", f'KEY = "{API_KEY}"', "API key"),
        ("creds/sa.json", SERVICE_ACCOUNT, "service-account"),
        ("onboard/config.py", f'XI = "{ELEVENLABS_KEY}"', "ElevenLabs key"),
        ("var-not/log.txt", f"xi-api-key: {ELEVENLABS_KEY}", "ElevenLabs key"),
        (".env", "OFFLINE=1\n", ".env"),
        ("private/registry.json", "{}", "private/"),
        ("var/events/e.json", "{}", "var/"),
    ],
)
def test_each_bad_file_fails_then_passes_once_removed(repo, rel, content, reason):
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    git(repo, "add", "-f", rel)
    code, out = guard(repo)
    assert code == 1, out
    assert f"GUARD FAIL: {rel}:" in out
    assert reason in out
    git(repo, "rm", "-q", "--cached", rel)
    path.unlink()
    code, out = guard(repo)
    assert code == 0, out


def test_large_file_outside_frames_and_vendor_fails(repo):
    big = repo / "web" / "big.bin"
    big.parent.mkdir(parents=True)
    big.write_bytes(b"\0" * (5 * 1024 * 1024 + 1))
    git(repo, "add", "web/big.bin")
    code, out = guard(repo)
    assert code == 1
    assert "over 5 MB" in out


def test_large_file_in_vendor_is_allowed(repo):
    big = repo / "vendor" / "lib.js"
    big.parent.mkdir(parents=True)
    big.write_bytes(b"\0" * (5 * 1024 * 1024 + 1))
    git(repo, "add", "vendor/lib.js")
    code, out = guard(repo)
    assert code == 0, out


def test_hex_hash_with_digit_run_is_not_a_phone(repo):
    lock = repo / "uv.lock"
    lock.write_text('hash = "sha256:ab05123456789cd"\n')
    git(repo, "add", "uv.lock")
    code, out = guard(repo)
    assert code == 0, out
