# Silah: Milestone 3 execution pack

Everything the team needs to pass Milestone 3 (closes **15 December 2026, 23:59 UAE time**) and to be ready for the final repository freeze (**19 December 2026, 23:59 UAE time**). Track 2, Community. Team Visionary.

Milestone 3 is pass or fail. The organisers asked for three things:

1. **A working core.** Ours: a visitor scans a numbered sticker, sees the seller's shop page, taps to order and gets a ready Arabic order message for the seller's WhatsApp. Sellers make their shop by voice (voice to shop) and approve it after hearing it read back. Sticker `000` always shows the invented seller S-00.
2. **Tested with at least 2 real people who tried it themselves**, in person or remotely.
3. **A short recording of the core being used, and written feedback from each tester** saying who they are and how they relate to the problem.

The code is not the risk. **Testers, recordings and written feedback are the risk**, and on 13 December we have none recorded. Read `RUN-PLAN.md` first.

## The form (organisers, 13 December)

Each track has its own form, in English. It asks for three things: the repository; what works and who tested it (2 or more real people outside the team, a role is enough, and what we learned); and a link that shows it working (a video, a live demo or a page in the repository). Testers can be anywhere. Any team member can submit, and the last save counts, so one named person saves each form.

## Start here

Each teammate: open `PROMPTS.md` and take your block.


| If you are | Read | Then do |
|---|---|---|
| Anyone on the team | `RUN-PLAN.md` | Take your rows for today |
| Recruiting or running a tester | `TEST-PLAN.md`, `FEEDBACK-FORM.md` | Book a tester, run the session, file the record |
| Thinking about a phone line for sellers | `TWILIO.md`, `AGENT.md` | Read the suggestions; nothing is created without Amir's yes |
| Submitting (one named person per track) | `SUBMISSION.md`, `BOARD.md` | Tick every row, then submit on the dashboard |

## Files

| File | What it is |
|---|---|
| `BOARD.md` | Every Milestone 3 and final requirement, with owner, status and evidence |
| `TEST-PLAN.md` | Who counts as a tester (visitors and sellers), session scripts, consent, recording, privacy |
| `FEEDBACK-FORM.md` | The written feedback form (Arabic and English) and the tester record we keep in the repository |
| `TWILIO.md` | How Silah can use the team's working Twilio and ElevenLabs line, and suggested changes |
| `AGENT.md` | Design of a seller line: the seller hears her morning line by phone and confirms which orders reached her |
| `elevenlabs/silah-seller-line/` | That agent as code (agent, prompt, webhook tool, tests). Not created in any account. |
| `RUN-PLAN.md` | Hour by hour plan to 15 December 23:59, then to 19 December, with risks and fallbacks |
| `SUBMISSION.md` | Draft text for the Milestone 3 dashboard |
| `PROMPTS.md` | One paste-in prompt per teammate, working from main |
| `.env.example` | Names of the variables the agent tool reads. Never values. |
| `tools/agentctl.py` | Shows, and only with `--yes` creates, the seller line agent and runs its simulated tests |
| `tools/pack.py` | Rebuilds `dist/silah-m3-pack.zip` |
| `dist/silah-m3-pack.zip` | This folder as one zip |

## Ground rules

- No phone numbers, seller names, keys or tokens in the repository. `scripts/guard.py` fails the build otherwise.
- Stand-in data says "STAND-IN DATA, NOT A RESULT". A tap is never counted as an order.
- Silah connects. It does not sell, deliver or take payment. We never say marketplace, except "not a marketplace".
- We state how each tester tried Silah. We never say a route we did not use.
- Creating an ElevenLabs agent, assigning a number, placing a call or spending credit needs Amir's yes.
- Only Lane 1 submits on the dashboard.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.
