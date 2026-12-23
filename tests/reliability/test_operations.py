"""Setup faults that only show in production."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_model_client_has_a_timeout():
    """Catches: no timeout on the translation call, made on the event loop of the only instance."""
    source = (ROOT / "onboard/providers.py").read_text()
    assert re.search(r"genai\.Client\([^)]*timeout", source, re.S)


def test_every_way_to_deploy_keeps_one_instance_warm():
    """A push to main used to set the minimum back to 0, undoing the demo-day setting."""
    workflow = (ROOT / ".github/workflows/deploy-main.yml").read_text()
    assert re.search(r'^\s+MIN_INSTANCES: "1"', workflow, re.M)
    script = (ROOT / "scripts/deploy.sh").read_text()
    assert re.search(r'^MIN_INSTANCES="\$\{MIN_INSTANCES:-1\}"', script, re.M)
    assert '--min-instances="$MIN_INSTANCES"' in script


def test_the_server_stops_only_after_its_events_are_stored(online):
    """An event whose page did not wait for it is still being written when Cloud Run stops the server."""
    from fastapi.testclient import TestClient

    from server.app import app
    from tests.reliability.conftest import EVENTS

    _, world = online()
    world.slow = {"events/": 0.8}
    with TestClient(app) as client:
        client.get("/s/000")
        assert world.names(EVENTS) == []
    assert len(world.names(EVENTS)) == 1


def test_the_server_starts_when_storage_is_down(online):
    from fastapi.testclient import TestClient

    from server.app import app

    _, world = online()
    world.down = True
    with TestClient(app) as client:
        assert client.get("/s/000").status_code == 200


def test_only_the_storage_module_talks_to_google_cloud_storage():
    """Everything goes through server/cloud.py, where the time limits, the shared client and the preconditions are."""
    users = [p.relative_to(ROOT).as_posix() for folder in ("server", "onboard") for p in (ROOT / folder).glob("*.py")
             if "google.cloud import storage" in p.read_text(encoding="utf-8")]
    assert users == ["server/cloud.py"]


def test_no_write_that_follows_a_read_goes_past_its_condition():
    """put() overwrites whatever is there, so a function that also reads the store must use update(), or write() with
    the version it read. Two server processes run at once in every deploy."""
    wrong = []
    for p in sorted((ROOT / "server").glob("*.py")):
        if p.name == "private_store.py":
            continue
        for f in (n for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef)):
            called = {ast.unparse(c.func) for c in ast.walk(f) if isinstance(c, ast.Call)}
            if "private_store.put" in called and called & {"private_store.get", "private_store.read", "_open", "_log", "get"}:
                wrong.append(f"{p.name}: {f.name}")
    assert wrong == []
