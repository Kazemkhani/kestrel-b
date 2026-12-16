# The Silah seller line: an ElevenLabs agent design

> **Update, 16 December 2026 (plan/PHONE-FIRST-SELLER.md).** The seller line now does three jobs: it builds her shop from one call (`create_draft_shop`, `publish_shop`, WP-P1), reads her new requests and records her own answers (`get_seller_orders`, `set_order_status`, WP-P3), and reads the morning line below. The routes exist in `server/app.py`, behind the header secret `SILAH_AGENT_TOOL_KEY`; the seller is read only from a server-signed `call_token` (`server/call_token.py`), never from the caller. The current agent, prompt and tools are in `elevenlabs/silah-seller-line/`. Still nothing is created in any account without Amir's yes (`coordination/lane-1.md`, 16 Dec).

> **Update, 17 December 2026.** With Amir's yes of 16 Dec the agent exists in ElevenLabs (no number, no call; ids in `var/silah-seller-line.json`). Simulated persona calls (`tools/personas.py`, results in `docs/proof/PHONE-LIVE-TESTS.md`) changed it: the model is now `claude-sonnet-5-5`; the agent asks "Am I speaking with the seller herself?" and `set_order_status` needs `speaking_with_seller` true, so a worker or relative cannot answer for her; it says how Silah got the number and offers to stop; it never hangs up in silence.

The team's ElevenLabs and Twilio phone line works and is tested on the Saqi side. Silah has no phone agent. This file proposes one, as code in `elevenlabs/silah-seller-line/`, so that the team can decide whether to build it. **Nothing here is created in any account.** Creating the agent, assigning a number or placing a call needs Amir's yes.

It is not on the Milestone 3 critical path. Silah's core (sticker, shop page, order text, voice to shop) passes Milestone 3 with real testers alone. Build this after the testers are booked, or after 15 December.

## 1. Why a seller line

Silah's one number is **enquiries that reach the seller more than 24 hours after the first scan, as the seller confirms** (`docs/STRATEGY.md`). A tap is never an order. So the hard part is not counting taps; it is getting the seller's confirmation, every day, from someone who may not read well, may not open an app, and is busy at a stall.

A short phone call in Gulf Arabic each morning does both jobs: it tells her what her stickers did (her morning line, WP-16, already written to `data/morning/<seller>/<date>.json`), and it asks her which order codes reached her. Her answers become `confirm` events (`received`, `answered`, `sold`) once a teammate checks them. That makes the headline number something a seller said, not something we inferred.

## 2. Purpose, persona, first message

- **Purpose**: read the seller's morning line; collect which order codes reached her, which she answered and which became a sale; ask whether she wants the call daily.
- **Persona**: Silah, "the tie". Warm, respectful, brief, a helpful neighbour. A machine voice that says so.
- **First message** (Gulf Arabic, machine translated, needs a native check): "السلام عليكم، معك صِلة، صوت آلي من مشروع طلابي. هذه المكالمة مسجّلة للمشروع. أقرأ لك خبر الصباح عن ملصقاتك؟" English: "Hello, this is Silah, a machine voice from a student project. This call is recorded for the project. Shall I read you this morning's news about your stickers?"
- **Voices**: the Arabic and English voices the Saqi phone line already uses, so they are known to work on 8 kHz phone audio.
- **Prompt**: `elevenlabs/silah-seller-line/prompt.md`.

## 3. The flow

```
Greeting (machine voice, recorded, offer the news)
  -> yes: get_seller_morning_line(seller_code, lang) -> say_this (+ stand-in notice once)
  -> "Did any message with an order code reach you? Read me the code."
       -> repeat each code back -> answered? -> sale?
  -> "Would you like this call each morning?"
  -> thanks, goodbye, end_call
  busy -> thanks, end_call (no numbers)
```

**A design choice that matters**: order codes are six characters (`docs/CONTRACT.md`). Listening to six letters by phone is hard; reading them from the WhatsApp message on her own phone is easy. So the agent asks her to read the code, and repeats it back, rather than reading a list at her.

## 4. The one route Lane 4 must add

```
GET /api/agent/tools/get_seller_morning_line?seller=S-00&lang=ar
200 {
  "tool": "get_seller_morning_line", "ok": true,
  "seller": "S-00", "date": "2026-12-13", "stand_in": true,
  "order_taps": 3,
  "waiting_codes": ["7K3QMA", "M4PXRT", "Q8RJWN"],
  "say_this": "<text_ar or text_en from data/morning/S-00/<date>.json>",
  "label": "STAND-IN DATA, NOT A RESULT"
}
404 {"tool": "get_seller_morning_line", "ok": false, "error": "no morning line for this seller today"}
```

- Reads the newest `data/morning/<seller>/<date>.json` (or the private bucket copy, `docs/CONTRACT.md` section on the morning line). Never writes.
- Answers only stand-in sellers (`S-00`) until a real seller is tied to her own line in a way she agreed to. A caller cannot prove which seller she is, so no real seller's codes are read on an inbound call.
- Codes without the seller prefix, as the morning line already shows them.
- A test like `tests/server/test_agent_tool.py` beside the existing server tests.

## 5. After the call: from her words to a confirmation

1. ElevenLabs extracts `codes_received`, `codes_answered`, `codes_sold`, `wants_morning_line`, `seller_request`, `language` (`agent.json`, `data_collection`).
2. A teammate reads them (a ledger script like Saqi's `phone/ledger.py`) and, after checking each code exists for that seller, enters `confirm` events through the existing funnel path.
3. The agent never writes a confirmation itself. A person stays between her words and the number we report.

## 6. Edge cases

| Case | Expected |
|---|---|
| She reads a code that is not in `waiting_codes` | Repeat it back; the teammate checks it later; the agent does not argue |
| She says "I got lots of orders" with no codes | Thank her; record nothing as received; ask if she can read one code |
| She asks Silah to take payment or deliver | Silah connects; it does not sell, deliver or take payment |
| She gives a customer's name or number | Not repeated, not in any field |
| Tool down | "I cannot get this morning's news right now", polite end |
| She is busy | Thank, end at once, no numbers |
| Emergency | "Call 999 now", end call |
| English speaker | Switches language and voice |

## 7. Evaluation

`elevenlabs/silah-seller-line/tests.json` holds three simulated sellers (`ar_two_codes`, `en_no_codes`, `ar_busy`) with success conditions. `tools/agentctl.py test` creates the tests and runs them against the agent, then checks: the tool was called before any number, no number or code was said that is not in a tool result or the caller's words, and the data collection fields match what the caller said. It needs the agent to exist and Lane 4's route to be live.

## 8. How to build it, if the team decides to

1. Lane 4 adds the route in section 4, with its test; gates pass; deploy as usual (Lane 1).
2. `python3 m3/tools/agentctl.py show` prints the exact agent and tool requests. Read them.
3. With Amir's yes: `python3 m3/tools/agentctl.py create --yes` on the account that holds the working Twilio number. It creates the tool and the agent; it does not touch the number.
4. `python3 m3/tools/agentctl.py test` until all three scenarios pass.
5. To put it on a phone: assign a number in ElevenLabs to this agent (the Saqi line's number is taken; a second number costs money, so Amir decides), or test it in the ElevenLabs page's test call without any number.

## 9. Phase two, after the final: shop by phone

The same line could run voice to shop: the seller calls, describes what she sells, hears the read-back and says yes. It needs the post-call audio sent into `onboard.pipeline` and an approval step tied to the read-back hash, which is more than a week's work done safely. Mention it in the pitch as next, not as built.
