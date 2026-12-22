"""The real model calls behind onboard/pipeline.py, and record and replay for tests.

Model ids are pinned in docs/MODELS.md (read in each provider's documentation
on 10 Dec 2026):
- speech to text: ElevenLabs Scribe `scribe_v3`, key from ELEVENLABS_API_KEY;
- structuring and translation: Vertex AI `gemini-3.8-flash`, location global,
  project GOOGLE_CLOUD_PROJECT (default nova-signal-media), with Application
  Default Credentials (no key file);
- speech: ElevenLabs `eleven_v4`.

The ElevenLabs key is read from the environment of one shell only (exported
from the macOS Keychain). It is never written, printed or logged here, and an
error message never carries it. Every call is logged in
var/costs/voice-to-shop.jsonl (gitignored): Vertex tokens with an estimated
cost, ElevenLabs characters or audio seconds. Vertex spend is capped at USD 20.

The log is written twice for each paid call. Before the call, a reservation at the
most the call could cost: if that line cannot be written or the log cannot be read,
the call is refused (SpendNotRecorded), so no money is ever spent uncounted. After
the call, the true cost: if that second line cannot be written, the finished work is
kept and the reservation stays in the count, which can only make the cap stop us
sooner. The Dockerfile gives the image's user this one folder to write in. In the
cloud that folder lasts as long as the running instance, so the cap there is per
instance (one instance at most, scripts/deploy.sh); a new instance counts from zero.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = Path(__file__).resolve().parent / "prompts"
COST_LOG = ROOT / "var" / "costs" / "voice-to-shop.jsonl"
UAE = timezone(timedelta(hours=4))

STT_MODEL = "scribe_v3"
TEXT_MODEL = "gemini-3.8-flash"
TTS_MODEL = "eleven_v4"
VERTEX_LOCATION = "global"
DEFAULT_PROJECT = "nova-signal-media"
ELEVEN = "https://api.elevenlabs.io/v1"

# Conservative list prices per million tokens (the page lists 0.75 and 3.75 until 31 Dec 2026).
USD_PER_M_INPUT = 1.50
USD_PER_M_OUTPUT = 7.50
VERTEX_CAP_USD = 20.0
CALL_RESERVE_USD = 0.50  # held before each call, and refused unless this much is left under the cap
REFUSED_FREE = (400, 401, 403, 404, 429)  # answers that come before the model does any work
CLIENT_TIMEOUT_MS = 60_000  # a call nobody waits for any more still ends
ELEVEN_CHARACTER_CAP = 30_000  # of the account's 363,000 a month, for this work


class SpendCapReached(Exception):
    pass


class SpendNotRecorded(SpendCapReached):
    """The cost log cannot be read or written, so no paid call may start."""


class ProviderError(Exception):
    """A provider refused or failed. The message never holds a key."""


def _now() -> str:
    return datetime.now(UAE).replace(microsecond=0).isoformat()


def _sha(data: bytes | str) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


log = logging.getLogger("silah.costs")


class CostLog:
    """One line of JSON per event. A paid call is `reserve` before it and `settle` after it (same call_id);
    the count takes the settled line when there is one, else the reservation."""

    _lock = threading.Lock()  # check and reserve in one step: two calls at once cannot both take the last headroom

    def __init__(self, path: Path = COST_LOG):
        self.path = Path(path)

    def entries(self) -> list[dict]:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise SpendNotRecorded(f"the cost log cannot be read ({type(exc).__name__}): no paid call") from None
        try:
            return [json.loads(line) for line in text.splitlines() if line.strip()]
        except ValueError:  # a broken line hides a cost: never guess that it was nothing
            raise SpendNotRecorded("the cost log is damaged: no paid call until a person has read it") from None

    def _counted(self) -> list[dict]:
        """One entry per paid call: the last line written for each call_id, and every line without one."""
        plain, calls = [], {}
        for e in self.entries():
            if e.get("call_id"):
                calls[e["call_id"]] = e
            else:
                plain.append(e)
        return plain + list(calls.values())

    def vertex_usd(self) -> float:
        return sum(e.get("estimated_usd", 0.0) for e in self._counted() if e.get("provider") == "vertex")

    def eleven_characters(self) -> int:
        return sum(e.get("characters", 0) for e in self._counted() if e.get("provider") == "elevenlabs")

    def add(self, entry: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(entry, ts=_now()), ensure_ascii=False, sort_keys=True) + "\n")

    def reserve(self, entry: dict) -> str:
        """Check the cap and write the most this call can cost, before it is made. Raises SpendCapReached at the
        cap and SpendNotRecorded when the line cannot be written: either way the call must not be made."""
        call_id = secrets.token_hex(8)
        with self._lock:
            if entry.get("provider") == "vertex":
                self.check_vertex()
            else:
                self.check_eleven(entry.get("characters", 0))
            try:
                self.add(dict(entry, call_id=call_id, state="reserved"))
            except OSError as exc:
                raise SpendNotRecorded(f"the cost log cannot be written ({type(exc).__name__}): no paid call") from None
        return call_id

    def settle(self, call_id: str, entry: dict) -> None:
        """Write what the call really cost. Never raises: the work is already paid for and must not be thrown
        away, and the reservation above still counts at its full size."""
        try:
            with self._lock:
                self.add(dict(entry, call_id=call_id, state="settled"))
        except OSError as exc:
            log.warning("the true cost of a call was not written (%s); its reservation stays counted", type(exc).__name__)

    def check_vertex(self) -> None:
        if self.vertex_usd() + CALL_RESERVE_USD > VERTEX_CAP_USD:
            raise SpendCapReached(f"Vertex AI spend would pass USD {VERTEX_CAP_USD:.0f}: stopped")

    def check_eleven(self, characters: int) -> None:
        if self.eleven_characters() + characters > ELEVEN_CHARACTER_CAP:
            raise SpendCapReached(f"ElevenLabs characters would pass {ELEVEN_CHARACTER_CAP}: stopped")


def _eleven_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise ProviderError(
            "ELEVENLABS_API_KEY is not set: export it from the Keychain in this shell only "
            "(security find-generic-password -s elevenlabs-api -w)"
        )
    return key


def _post_eleven(path: str, **kwargs):
    import httpx

    try:
        r = httpx.post(f"{ELEVEN}{path}", headers={"xi-api-key": _eleven_key()}, timeout=180, **kwargs)
    except httpx.HTTPError as exc:  # the message names the host, never the header
        raise ProviderError(f"ElevenLabs request failed: {type(exc).__name__}") from None
    if r.status_code != 200:
        raise ProviderError(f"ElevenLabs answered {r.status_code}: {r.text[:300]}")
    return r


def speak(text: str, voice_id: str, language: str, out: Path, log: CostLog | None = None) -> Path:
    """ElevenLabs eleven_v4 text to speech, MP3. Characters are logged and capped."""
    log = log or CostLog()
    entry = {"provider": "elevenlabs", "model": TTS_MODEL, "op": "speech", "language": language, "characters": len(text), "file": out.name}
    call_id = log.reserve(entry)
    r = _post_eleven(
        f"/text-to-speech/{voice_id}",
        params={"output_format": "mp3_44100_64"},
        json={"text": text, "model_id": TTS_MODEL, "language_code": language, "seed": 7},
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(r.content)
    log.settle(call_id, entry)
    return out


class Live:
    """The real models: Scribe for speech to text, Gemini on Vertex AI for words."""

    stt_model = STT_MODEL
    text_model = TEXT_MODEL

    def __init__(self, log: CostLog | None = None):
        self.log = log or CostLog()
        self._client = None

    def transcribe(self, audio: bytes, mime: str) -> str:
        ext = {"audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/wav": "wav", "audio/ogg": "ogg", "audio/webm": "webm"}.get(mime, "bin")
        started = time.monotonic()
        entry = {"provider": "elevenlabs", "model": STT_MODEL, "op": "speech_to_text", "characters": 0}
        call_id = self.log.reserve(entry)
        r = _post_eleven(
            "/speech-to-text",
            files={"file": (f"voice-note.{ext}", audio, mime)},
            data={"model_id": STT_MODEL, "language_code": "ar", "tag_audio_events": "false", "diarize": "false"},
        )
        body = r.json()
        self.log.settle(call_id, dict(entry, audio_seconds=body.get("audio_duration_secs"),
                                      seconds_waited=round(time.monotonic() - started, 1)))
        return body.get("text", "")

    def _gemini(self, op: str, prompt: str) -> dict:
        from google import genai
        from google.genai import types

        if self._client is None:
            project = os.environ.get("GOOGLE_CLOUD_PROJECT") or DEFAULT_PROJECT
            self._client = genai.Client(vertexai=True, project=project, location=VERTEX_LOCATION,
                                        http_options=types.HttpOptions(timeout=CLIENT_TIMEOUT_MS))
        entry = {"provider": "vertex", "model": TEXT_MODEL, "op": op}
        call_id = self.log.reserve(dict(entry, estimated_usd=CALL_RESERVE_USD))
        started = time.monotonic()
        try:
            resp = self._client.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
            )
        except Exception as exc:
            if getattr(exc, "code", None) in REFUSED_FREE:  # refused before any work: nothing was charged
                self.log.settle(call_id, dict(entry, estimated_usd=0.0, refused=exc.code))
            raise
        u = resp.usage_metadata
        tokens_in = u.prompt_token_count or 0
        tokens_out = (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
        self.log.settle(call_id, dict(
            entry, input_tokens=tokens_in, output_tokens=tokens_out, seconds_waited=round(time.monotonic() - started, 1),
            estimated_usd=round(tokens_in / 1e6 * USD_PER_M_INPUT + tokens_out / 1e6 * USD_PER_M_OUTPUT, 6)))
        return json.loads(resp.text)

    def structure(self, transcript: str) -> dict:
        prompt = (PROMPTS / "structure_ar.md").read_text(encoding="utf-8") + "\n" + transcript
        return self._gemini("structure", prompt)

    def translate(self, fields: dict) -> dict:
        prompt = (PROMPTS / "translate.md").read_text(encoding="utf-8") + "\n" + json.dumps(fields, ensure_ascii=False, indent=2)
        return self._gemini("translate", prompt)


class Recorder:
    """Wraps real models and keeps every input hash and output, for replay in tests."""

    def __init__(self, inner):
        self.inner = inner
        self.stt_model = inner.stt_model
        self.text_model = inner.text_model
        self.record: dict = {"stt_model": inner.stt_model, "text_model": inner.text_model}

    def transcribe(self, audio: bytes, mime: str) -> str:
        out = self.inner.transcribe(audio, mime)
        self.record["transcribe"] = {"input_sha256": _sha(audio), "output": out}
        return out

    def structure(self, transcript: str) -> dict:
        out = self.inner.structure(transcript)
        self.record["structure"] = {"input_sha256": _sha(transcript), "output": out}
        return out

    def translate(self, fields: dict) -> dict:
        out = self.inner.translate(fields)
        self.record["translate"] = {"input_sha256": _sha(json.dumps(fields, ensure_ascii=False, sort_keys=True)), "output": out}
        return out


class Replay:
    """Plays a recording back; refuses an input that differs from the one recorded."""

    def __init__(self, record: dict):
        self.record = record
        self.stt_model = record["stt_model"]
        self.text_model = record["text_model"]

    def _get(self, op: str, digest: str):
        entry = self.record[op]
        if entry["input_sha256"] != digest:
            raise ProviderError(f"replay: the input to {op} differs from the recording")
        return json.loads(json.dumps(entry["output"]))

    def transcribe(self, audio: bytes, mime: str) -> str:
        return self._get("transcribe", _sha(audio))

    def structure(self, transcript: str) -> dict:
        return self._get("structure", _sha(transcript))

    def translate(self, fields: dict) -> dict:
        return self._get("translate", _sha(json.dumps(fields, ensure_ascii=False, sort_keys=True)))
