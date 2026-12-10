"""The deploy image carries every folder the server needs.

On 10 Dec 2026 a deploy failed because server/app.py imported shipping/ and the image did not copy it. This
test walks the imports from server/app.py, follows every top-level folder of this repository that is
reached (transitively), adds the folders the server reads files from at run time, and checks that each one
is copied by the Dockerfile and let through both allow-lists (.dockerignore and .gcloudignore).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Folders the server reads from disk, not through imports: the pages and their files, the data bundle,
# the stand-in bundle, and the built site.
RUNTIME_FOLDERS = {"web", "data", "fixtures/bundle", "dist/site"}


def local_packages() -> set[str]:
    return {p.name for p in ROOT.iterdir() if p.is_dir() and (p / "__init__.py").is_file()}


def imported_top_levels(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def folders_the_server_imports() -> set[str]:
    packages = local_packages()
    seen: set[str] = set()
    todo = ["server"]
    while todo:
        pkg = todo.pop()
        if pkg in seen:
            continue
        seen.add(pkg)
        for py in (ROOT / pkg).rglob("*.py"):
            for name in imported_top_levels(py) & packages:
                if name not in seen:
                    todo.append(name)
    return seen


def test_the_walk_finds_what_the_server_really_imports():
    found = folders_the_server_imports()
    assert {"server", "shipping"} <= found  # shipping/ is the folder that was missing on 10 Dec


def test_every_folder_the_server_needs_is_in_the_image_and_both_allow_lists():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    copied = set(re.findall(r"^COPY\s+(\S+?)/?\s+\S+$", dockerfile, re.M))
    allow = {}
    for name in (".dockerignore", ".gcloudignore"):
        lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
        allow[name] = {line[2:].strip("/") for line in lines if line.startswith("!/")}
    needed = folders_the_server_imports() | RUNTIME_FOLDERS
    for folder in sorted(needed):
        assert folder in copied, f"Dockerfile does not COPY {folder}/"
        top = folder.split("/")[0]
        for name, allowed in allow.items():
            assert top in allowed, f"{name} does not let {top}/ through (add !/{top}/)"
