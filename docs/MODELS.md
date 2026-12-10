# Models

Every model the product calls, pinned to the exact ID read in the provider's own documentation on the day. Never typed from memory.

| Purpose                                                                                                      | Model ID           | Provider and location                                                     | Checked on  | Where it was read                                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------ | ------------------ | ------------------------------------------------------------------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Speech to text of the seller's Arabic voice note                                                             | `scribe_v3`        | ElevenLabs, `POST https://api.elevenlabs.io/v1/speech-to-text`            | 10 Dec 2026 | elevenlabs.io/docs/models ("most accurate model for recorded audio, successor to scribe_v2"); elevenlabs.io/docs/api-reference/speech-to-text/convert |
| Structuring her words into products (quotes only, never numbers) and translation into en, hi, ur, ml, ru, zh | `gemini-3.8-flash` | Vertex AI, project `nova-signal-media`, location `global`                 | 10 Dec 2026 | docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/3-8-flash (model ID, `global` listed, audio and text input)                          |
| The stand-in seller's voice note and the shop page read aloud ("listen")                                     | `eleven_v4`        | ElevenLabs, `POST https://api.elevenlabs.io/v1/text-to-speech/<voice_id>` | 10 Dec 2026 | `tatweer/ELEVENLABS.md` (`GET /v1/models` on the account); elevenlabs.io/docs/api-reference/text-to-speech/convert                                    |

## Rules

- The language model may word and translate. It never produces a number: `onboard/numbers.py` reads every price from the seller's own words in the transcript (`docs/CONTRACT.md` section 2.1.1).
- Speech to text moved from Gemini to ElevenLabs Scribe on 10 Dec 2026 at Amir's request (Scribe handles Gulf dialect better, `tatweer/ELEVENLABS.md`).
- Credentials: Vertex AI uses Application Default Credentials on the laptop (`gcloud auth application-default login`) and the Cloud Run service account when deployed. The ElevenLabs key lives in the macOS Keychain and is exported into one shell only (`ELEVENLABS_API_KEY`); it is never written to a file, a log or a commit, and `scripts/guard.py` fails on its shape.
- Spend: Vertex AI calls are capped at USD 20 for voice to shop, estimated before each call at the conservative list price (USD 1.50 per million input tokens, USD 7.50 per million output tokens; the page lists 0.75 and 3.75 until 31 Dec 2026). Every call, with its tokens, ElevenLabs characters or audio seconds, is logged in `var/costs/voice-to-shop.jsonl` (gitignored).
- Voices: only ElevenLabs premade voices (the platform's stock voices), never a voice cloned from a real person (`tatweer/ELEVENLABS.md`). Every machine voice is labelled as one on the page.
