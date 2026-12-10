# Lane 1 task

Voice to shop (promised in the Check-in 2 plan for 15 December). 2026-12-10 (UAE), Claude Code (Opus 5.5) working for Amir. Branch `dev`, pushed to `origin dev` only.

Goal: one Arabic voice note and up to six product photos become a seller's catalogue entry in the contract's shape, read back in Arabic, published only with an explicit approve flag, and rendered on the shop page in seven languages with her voice clip and a "listen" button.

Providers (coordinator's change of 10 Dec, Amir's request, `tatweer/ELEVENLABS.md`): speech to text on ElevenLabs Scribe; structuring and translation on Vertex AI Gemini in project nova-signal-media; the stand-in voice note and the pre-generated "listen" audio on ElevenLabs `eleven_v4`. Keys and credentials never in the repository; spend capped at USD 20 (Vertex) and logged with ElevenLabs characters in a gitignored file.

## Acceptance checks

```
uv run pytest -q tests/onboard tests/server tests/web      # n passed, none failed
uv run python -m onboard make ... (stand-in audio, model mocked)   # DRAFT OK, read-back printed
uv run python -m onboard approve ... without --approve             # refused, exit 2
curl -s localhost:8080/s/000?lang=<each of 7>                    # 200, the entry in that language
grep -rEn "[0-9]{9,}" onboard server web | grep -v 971000000000 | wc -l   # 0
git status --porcelain private var | wc -l                         # 0
bash scripts/gates.sh                                              # ALL GATES PASS
```

## Steps

Unit 1 (contract, guard, numbers rule, pipeline with a mocked model)

- [x] guard catches an ElevenLabs-shaped key (test first)
- [x] contract: ru and zh languages; additive seller keys (transcript_ar, description, intro, quotes, made_by)
- [x] onboard/numbers.py: Arabic price words and digits to a value, or nothing (test first)
- [x] onboard/pipeline.py: transcript to draft, quote checks, translation number checks, catalogue, approve gate (test first)
- [x] commit

Unit 2 (real calls, stand-in data)

- [x] onboard/providers.py: Scribe, Gemini, eleven_v4, spend cap and cost log
- [x] stand-in voice note (STAND-IN, invented seller) with eleven_v4; invented product photos drawn by code
- [x] one real run; recorded model outputs committed; replay test byte-identical
- [x] funnel.standin takes S-00 from the approved voice catalogue; G4 green
- [x] commit

Unit 3 (shop page)

- [x] seven languages, RTL for ar and ur, voice clip, listen button with committed eleven_v4 audio
- [x] tests (server and browser), phone-size screenshots looked at
- [ ] presenter read-back page behind PRESENTER_CODE if time allows (not built: Open)
- [x] gates, push dev, closeout
