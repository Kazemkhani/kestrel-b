# Models

Every model the product calls, pinned to its exact ID. The first three were read in the provider's own documentation on the day shown; the phone agent's are as set in `m3/elevenlabs/silah-seller-line/agent.json`.

| Purpose                                                                                                      | Model ID           | Provider and location                                                     | Checked on  | Where it was read                                                                                                                                     |
| ------------------------------------------------------------------------------------------------------------ | ------------------ | ------------------------------------------------------------------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Speech to text of the seller's Arabic voice note                                                             | `scribe_v3`        | ElevenLabs, `POST https://api.elevenlabs.io/v1/speech-to-text`            | 10 Dec 2026 | elevenlabs.io/docs/models ("most accurate model for recorded audio, successor to scribe_v2"); elevenlabs.io/docs/api-reference/speech-to-text/convert |
| Structuring her words into products (quotes only, never numbers) and translation into en, hi, ur, ml, ru, zh | `gemini-3.8-flash` | Vertex AI, location `global`, in the deployed service's own project (from a laptop, the project named in the shell)                 | 10 Dec 2026 | docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/3-8-flash (model ID, `global` listed, audio and text input)                          |
| The stand-in seller's voice note and the shop page read aloud ("listen")                                     | `eleven_v4`        | ElevenLabs, `POST https://api.elevenlabs.io/v1/text-to-speech/<voice_id>` | 10 Dec 2026 | `tatweer/ELEVENLABS.md` (`GET /v1/models` on the account); elevenlabs.io/docs/api-reference/text-to-speech/convert                                    |
| The phone agent: what it says and which tool it calls | `claude-sonnet-5-5`; backups `gemini-3.5-flash`, then `claude-haiku-5-5` | Through ElevenLabs agents | 17 Dec 2026 | Chosen after the comparison in `docs/proof/PHONE-LIVE-TESTS.md` |
| The phone agent's voice | `eleven_v4_turbo` | ElevenLabs agents | 17 Dec 2026 | `agent.json` |

The tools behind the pictures and the films are in `LIBRARIES.md`; the product does not call them.

## Rules

- The language model may word and translate. It never produces a number: `onboard/numbers.py` reads every price from the seller's own words in the transcript (`docs/CONTRACT.md` section 2.1.1).
- Speech to text moved from Gemini to ElevenLabs Scribe on 10 Dec 2026 at Amir's request (Scribe handles Gulf dialect better, `tatweer/ELEVENLABS.md`).
- Credentials: Vertex AI uses Application Default Credentials on the laptop (`gcloud auth application-default login`) and the Cloud Run service account when deployed. The ElevenLabs key lives in the macOS Keychain and is exported into one shell only (`ELEVENLABS_API_KEY`); it is never written to a file, a log or a commit, and `scripts/guard.py` fails on its shape.
- Spend: Vertex AI calls are capped at USD 20 for voice to shop, estimated before each call at the conservative list price (USD 1.50 per million input tokens, USD 7.50 per million output tokens; the page lists 0.75 and 3.75 until 31 Dec 2026). Every call is written to `var/costs/voice-to-shop.jsonl` (gitignored) before it starts, at the most it could cost, and corrected afterwards with its tokens, ElevenLabs characters or audio seconds. If that first line cannot be written, the call is not made.
- Voices: ElevenLabs premade voices and its voice library (the sample shop's Arabic is "Latifa", from the library). We cloned nobody's voice. The sample shop's voice note says on the page that it is a sample in a machine voice. The "Hear this shop in your language" button is also a machine voice; the page does not say so.
