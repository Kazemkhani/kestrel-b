# Twilio and ElevenLabs for Silah: what to reuse and suggested changes

The team's Twilio number and ElevenLabs phone agent work and are tested, on the Saqi line (`kestrel-a/phone/`). Silah has an agent in ElevenLabs since 17 December 2026 (`AGENT.md`) but no number of its own, and it has called nobody. Milestone 3 for Silah does not need a phone line: the core is the sticker, the shop page, the order text and voice to shop. This file says what Silah can reuse if the team adds the seller line in `AGENT.md`, and which changes we suggest.

## What Silah already uses from ElevenLabs

- **Voice to shop** (`onboard/`): ElevenLabs Scribe (`scribe_v3`) turns the seller's Arabic voice note into text; Gemini on Vertex structures it; ElevenLabs speech makes the read-back. Key from `ELEVENLABS_API_KEY` in the shell only. Capped by `ELEVEN_CHARACTER_CAP`.
- **Listen audio** for the stand-in shop (`scripts/listen_audio.py`).

No Twilio is used by Silah today.

## If the team adds the seller line

```
Seller's phone  <->  Twilio number  <->  ElevenLabs agent "Silah seller line"
                                              | webhook (read only)
                                              v
                    Silah service: /api/agent/tools/get_seller_morning_line   (Lane 4 adds it)
```

Options for the number, cheapest first:

| Option | Cost | Catch |
|---|---|---|
| **A. No number: ElevenLabs test call in the browser** | No Twilio cost | Not a real phone call; fine for team checks and for a demo, not for a seller at a stall |
| **B. Outbound only, from the existing number** | Per minute only | That number is assigned to Saqi for inbound calls. Outbound calls name the agent per call (`agent_id` in the outbound request), so Silah can call out from the same number without taking it from Saqi. Check this on one teammate call first |
| **C. A second Twilio number** | Monthly number fee plus minutes | Needs Amir's yes. A UAE number needs registration; a US number means a seller pays international rates to call it |

We suggest **B for testing**, with Amir's yes per call, and **A for the demo** if no seller agrees to a call.

## Suggested changes

1. **Silah does not need Twilio for Milestone 3.** Spend this week's time on testers.
2. **If the seller line is built, call out rather than wait for calls in.** A seller at a stall will not dial a US number; a call at a time she chose is how a morning line works.
3. **Ask the time she wants the call** in the test session, and keep it in the tester record (route M), not in the repository with any number.
4. **Keep call limits low**: 2 at a time, 20 a day, 3 minutes a call (already in `elevenlabs/silah-seller-line/agent.json`).
5. **Keep Twilio recording off**; ElevenLabs keeps the conversation audio. Say "this call is recorded" in the first message (already in the design).
6. **Check the Twilio balance before any call day**; it is shared with Saqi. Any top up is Amir's or Mustafo's decision.

## Call checks, once the agent exists (teammates only, not testers)

| # | Case | Pass when |
|---|---|---|
| C1 | Arabic seller says yes to the news | Reads S-00's `say_this` with the count from the tool; stand-in said once |
| C2 | Seller reads two codes | Repeats both back letter by letter; fields `codes_received` hold both |
| C3 | Seller is busy | Thanks her and ends within two turns, no numbers |
| C4 | Seller asks about payment | Silah connects; it does not sell, deliver or take payment |
| C5 | English seller | Switches to English |
| C6 | Tool down | Says it cannot get the news, invents nothing |

`python3 m3/tools/agentctl.py test` runs C1, C3 and C4 as simulations.
