"""She is never told her page is in seven languages when it is not (the silent Arabic-only shop, 23 Dec 2026).

A translation can fail, be refused by the spending cap, or take too long. Her shop still goes ahead in Arabic,
and both tools say which languages are live, with a sentence for the agent in Arabic and English."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pytest

from onboard import providers
from server import agent_tools, catalogue, private_store

from tests.phone.conftest import HEADERS, StubModels, publish_call_shop, shop_call, tok

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "m3" / "elevenlabs" / "silah-seller-line"
URL = "/api/agent/tools/create_draft_shop"
ALL = ["ar", "en", "hi", "ur", "ml", "ru", "zh"]


class Failing:
    text_model = "stub"
    error: Exception = RuntimeError("no permission")

    def translate(self, fields):
        raise self.error


class OverTheCap(Failing):
    error = providers.SpendCapReached("stopped")


class CannotCount(Failing):
    error = providers.SpendNotRecorded("cannot write")


class Slow(StubModels):
    def translate(self, fields):
        time.sleep(2)
        return super().translate(fields)


class EnglishOnly(StubModels):
    def translate(self, fields):
        return {"en": super().translate(fields)["en"]}


def says_seven(text: str) -> bool:
    return bool(re.search(r"seven|سبع|\b7\b|٧", text))


def test_all_seven_are_said_only_when_all_seven_are_there(phone):
    draft = phone.post(URL, json=shop_call(), headers=HEADERS).json()
    assert draft["languages"] == ALL and draft["languages_missing"] == [] and draft["all_seven_languages"] is True
    assert draft["translation"] == "done"
    body = publish_call_shop(phone)
    assert body["languages"] == ALL
    assert "seven languages" in body["say_this_en"] and "سبع لغات" in body["say_this_ar"]


@pytest.mark.parametrize("models, outcome", [(Failing, "failed"), (OverTheCap, "spend_stopped"),
                                             (CannotCount, "spend_stopped"), (Slow, "timed_out")])
def test_when_translation_fails_both_answers_say_arabic_only(phone, monkeypatch, models, outcome):
    monkeypatch.setitem(agent_tools.MODELS, "factory", models)
    monkeypatch.setattr(agent_tools, "TRANSLATE_SECONDS", 0.2)
    r = phone.post(URL, json=shop_call(), headers=HEADERS)
    assert r.status_code == 200, r.text  # her shop still goes ahead
    draft = r.json()
    assert draft["translation"] == outcome
    assert draft["languages"] == ["ar"] and draft["languages_missing"] == ALL[1:]
    assert draft["all_seven_languages"] is False
    assert not says_seven(draft["say_languages_en"]) and not says_seven(draft["say_languages_ar"])
    published = phone.post("/api/agent/tools/publish_shop", headers=HEADERS, json={
        "call_token": tok(), "read_back_sha256": draft["read_back_sha256"], "seller_said_yes": True}).json()
    assert published["languages"] == ["ar"] and published["all_seven_languages"] is False
    assert "in Arabic only for now" in published["say_this_en"] and "بالعربية فقط" in published["say_this_ar"]
    assert not says_seven(published["say_this_en"]) and not says_seven(published["say_this_ar"])
    assert catalogue.seller("S-91")["languages"] == ["ar"]


def test_a_partly_translated_shop_names_the_languages_it_has(phone, monkeypatch):
    monkeypatch.setitem(agent_tools.MODELS, "factory", EnglishOnly)
    body = publish_call_shop(phone)
    assert body["languages"] == ["ar", "en"]
    assert "Arabic and English." in body["say_this_en"] and "العربية والإنجليزية" in body["say_this_ar"]
    assert not says_seven(body["say_this_en"]) and not says_seven(body["say_this_ar"])


def test_a_slow_translation_never_outlasts_the_request(phone, monkeypatch):
    """Cloud Run's limit and the agent tool's own limit are read from where they are set."""
    cloud = int(re.search(r"--timeout=(\d+)s", (ROOT / "scripts" / "deploy.sh").read_text(encoding="utf-8")).group(1))
    tool = json.loads((SPEC / "tools" / "create_draft_shop.webhook.json").read_text(encoding="utf-8"))["response_timeout_secs"]
    assert agent_tools.TRANSLATE_SECONDS + 5 <= min(cloud, tool)
    monkeypatch.setitem(agent_tools.MODELS, "factory", Slow)
    monkeypatch.setattr(agent_tools, "TRANSLATE_SECONDS", 0.2)
    start = time.monotonic()
    assert phone.post(URL, json=shop_call(), headers=HEADERS).status_code == 200
    assert time.monotonic() - start < 1.5


def test_the_reason_is_logged_without_her_words(phone, monkeypatch, caplog):
    monkeypatch.setitem(agent_tools.MODELS, "factory", Failing)
    phone.post(URL, json=shop_call(), headers=HEADERS)
    assert "translation failed (RuntimeError)" in caplog.text and "خلاص" not in caplog.text


def test_a_store_that_cannot_be_written_is_an_error_never_a_done(phone, monkeypatch):
    """The deployed service on 23 Dec 2026: it could read the private store and not write it."""
    def refuse(*_a, **_k):
        raise private_store.StoreUnavailable("Forbidden")

    sha = phone.post(URL, json=shop_call(), headers=HEADERS).json()["read_back_sha256"]
    from onboard import pipeline

    monkeypatch.setattr(pipeline, "publish", lambda *a, **k: (_ for _ in ()).throw(PermissionError("read-only")))
    r = phone.post("/api/agent/tools/publish_shop", headers=HEADERS,
                   json={"call_token": tok(), "read_back_sha256": sha, "seller_said_yes": True})
    assert r.status_code == 503 and r.json()["ok"] is False and "say_this_en" not in r.json()
    monkeypatch.setattr(private_store, "put", refuse)
    r = phone.post(URL, json=shop_call(), headers=HEADERS)
    assert r.status_code == 503 and r.json()["ok"] is False


def test_a_draft_that_cannot_be_deleted_does_not_hide_that_her_page_is_online(phone, monkeypatch):
    def refuse(*_a, **_k):
        raise private_store.StoreUnavailable("Forbidden")

    monkeypatch.setattr(private_store, "delete", refuse)
    assert publish_call_shop(phone)["ok"] is True and catalogue.seller("S-91") is not None


def test_the_agent_is_told_to_say_the_true_languages():
    prompt = (SPEC / "prompt.md").read_text(encoding="utf-8")
    for rule in ("Then say `say_languages_ar`", "names the languages her page really has",
                 "If `all_seven_languages` is false, her page is not in seven languages"):
        assert rule in prompt, rule
    assert not re.search(r"in seven languages", prompt.replace("her page is not in seven languages", ""))
    for tool in ("create_draft_shop", "publish_shop"):
        spec = json.loads((SPEC / "tools" / f"{tool}.webhook.json").read_text(encoding="utf-8"))
        assert "languages her page" in spec["description"], tool


def test_the_image_gives_its_user_the_cost_folder_and_nothing_else():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert providers.COST_LOG.relative_to(ROOT).parent.as_posix() == "var/costs"
    before_user = docker.split("\nUSER silah")[0]
    assert "mkdir -p var/costs && chown silah var/costs" in before_user
    assert docker.count("chown") == 1
