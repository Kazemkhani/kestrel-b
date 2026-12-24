"""The simulated callers' tool still works with signed order codes: every persona's rehearsal state holds its own orders."""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "m3" / "tools"))
import personas  # noqa: E402


@pytest.mark.parametrize("pid", [k for k, p in personas.PERSONAS["personas"].items() if p["call_purpose"] == "orders"])
def test_the_rehearsal_orders_keep_the_codes_the_mocked_call_uses(pid):
    from server import catalogue, orders, visitor

    before = dict(os.environ)
    kept = (catalogue.PRIVATE, visitor.MIN_AGE_SECONDS, orders.MIN_VIEW_SECONDS)
    from server import agent_tools

    factory = agent_tools.MODELS["factory"]
    try:
        with personas.local_server() as loc:
            state = personas.setup(loc, pid)
            stored = loc.state()["orders"]
            assert set(state["codes"] + state["other"]) == set(stored)
    finally:
        os.environ.clear()
        os.environ.update(before)
        catalogue.PRIVATE, visitor.MIN_AGE_SECONDS, orders.MIN_VIEW_SECONDS = kept
        agent_tools.MODELS["factory"] = factory
        from server import ratelimit, registry

        catalogue._cache.clear()
        registry.clear_cache()
        ratelimit.reset()
