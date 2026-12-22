# Voice to shop (`onboard/`)

One Arabic voice note and up to six product photos become a seller's catalogue entry, read back to her in Arabic, and published only with an explicit approval. Shape: `docs/CONTRACT.md` section 2.1.1. Models: `docs/MODELS.md`.

## The flow

```
export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only, never a file
uv run python -m onboard make --seller S-01 --audio note.m4a --photo 1.jpg --photo 2.jpg \
    --market-en "..." --market-ar "..." --town "..." --stall-kind dates [--voice-playable]
#   -> var/onboard/S-01/ (gitignored): the draft, the Arabic read-back and its sha256. Nothing is published.
uv run python -m onboard readback --seller S-01     # read every product, unit and price aloud to her
uv run python -m onboard approve --seller S-01 --sha <sha256> --approve
#   -> only after she said yes: private/catalogue/S-01.json and private/media/S-01/ on a laptop,
#      the private bucket when deployed. Without --approve, or with another hash: NOT PUBLISHED, exit 2.
```

## Rules the code enforces

- Speech to text: ElevenLabs Scribe (`scribe_v3`). Structuring and translation: Gemini (`gemini-3.8-flash`) on Vertex AI.
- The language model only points at her words. `onboard/numbers.py` reads every price from her words; a price quote must cover one whole number in the transcript. A price she did not say stays null ("not stated: ask her"), never invented. A translation that adds a number is dropped.
- Phone-like numbers in her words are removed in any form (digits of any script, any separators, digits said one by one).
- Her transcript is never published for a real seller: the page shows the short description she heard in the read-back. Her voice note is published only with `--voice-playable` (she agreed); photos go to products in the order she named them.
- Every call is logged in `var/costs/voice-to-shop.jsonl` (gitignored); Vertex AI spend is capped at USD 20.

## The stand-in seller S-00

`scripts/standin_voice.py` speaks an invented script with a voice from the ElevenLabs voice library; the four product pictures were made with AI (`fixtures/inputs/voice/S-00/pictures.json`); the real pipeline then made `fixtures/inputs/voice/S-00/catalogue.json`, with the model outputs recorded in `model-record.json`. `tests/onboard/test_standin_replay.py` replays them with no network and rebuilds the catalogue byte for byte. `scripts/listen_audio.py` makes the page's listen audio.

## Not built yet

- A way for a seller to send a voice note herself: there is no address or number for it. A teammate records it with her.
- The presenter page for the phone at the stall (record, photograph, read back, approve in the browser). Today a teammate uses the command.
- Corrections at the read-back: if she corrects a product, record the note again or drop it; there is no edit command.
