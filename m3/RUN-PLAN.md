# Run plan: Silah to Milestone 3 and the final

All times UAE (UTC+4). Milestone 3 closes **Tuesday 15 December, 23:59**. Our target: **submitted by 21:00 on 15 December**.

## The constraint

Amir (Lane 1, the only one who submits) is at another hackathon on 13 December until about 23:00, at VertiExpo from 14 to 16 December, and has a PhD deadline at 17:00 on 15 December. **Lanes 2 to 5 own testers, recordings and feedback.** Amir reviews and submits.

Silah and Saqi share the same people this week. Book Silah testers alongside Saqi testers: one family visit can give a Saqi tester and a Silah tester.

## Sunday 13 December

| Time | Who | What | Done when |
|---|---|---|---|
| By 16:00 | Piyusha (Lane 5) | Send the recruitment message (`TEST-PLAN.md`) to at least 6 people, including at least 3 sellers | 6 asked |
| By 16:00 | Syed (Lane 4) | Open `/s/000` on the deployed site on two phones; check the shop, the order tap and the order text; print 5 copies of the sticker 000 QR for sessions | Works on both; QR printed |
| By 18:00 | Syed | Run voice to shop once end to end on a teammate's voice note with a test seller code (S-90): `make`, `readback`. Do not run `approve` | Read-back plays |
| By 21:00 | Piyusha | Book 4 testers (2 sellers, 2 visitors) into slots on 14 and 15 December, with route and session owner | 4 booked |

## Monday 14 December

| Time | Who | What | Done when |
|---|---|---|---|
| 10:00 to 20:00 | Session owners | Run sessions. Consent first. Record. Written feedback the same session | Record filed the same day |
| Within 2 hours | Session owner | File `docs/proof/testers/T2-0N.md`, upload clip unlisted, update `BOARD.md` | Rows M3.2 to M3.4 updated |
| 21:00 | Piyusha | **Gate 1**: if fewer than 2 done, each lane books one person for the morning of 15 December (route V by video call is quickest) | 2 done or bookings made |

## Tuesday 15 December

| Time | Who | What | Done when |
|---|---|---|---|
| 09:00 to 13:00 | Session owners | Back-up sessions | 2 or more done |
| By 13:00 | Piyusha | Best clip trimmed to 60 to 120 seconds, labelled with its date | Link ready |
| By 14:00 | Piyusha | Fill `SUBMISSION.md` from the records; check every sentence | Draft ready |
| By 14:00 | Syed | `bash scripts/gates.sh` on main after the m3 merge | ALL GATES PASS |
| 17:00 to 18:00 | Amir | Read and correct the draft | Approved |
| **By 21:00** | Amir | Submit; screenshot the confirmation into `docs/proof/` | Submitted |

## 16 to 19 December (freeze 19 December, 23:59)

| Day | Who | What |
|---|---|---|
| 16 | Syed | Fix what testers found confusing; WP-13 unit 3 (wa.me) for a real seller who agreed |
| 16 | Piyusha | Native Arabic check of the morning line template and order text; ask any Al Dhafra entity we spoke to for a Silah-specific letter |
| 17 | Syed, Mustafo | If the team wants it: the `get_seller_morning_line` route, then the seller line agent (`AGENT.md`) with Amir's yes |
| 18 | Amir | Choose the licence (MIT recommended) |
| 19, by 20:00 | Amir | Final gates, tag `final-2026-12-19` |

## Risks and fallbacks

| Risk | Fallback |
|---|---|
| No seller agrees to test by 14 December | Two visitors pass Milestone 3; keep asking sellers for the final |
| A seller agrees to try but not to be recorded | Her test and written feedback count; record a visitor session instead |
| Voice to shop fails on the day (keys, Vertex) | Run route M (morning line) with her instead; still a seller test |
| Deployed site slow | Open `/s/000` 2 minutes before the session |
| A tester thinks a message was sent to a real seller | Say before and after: sticker 000 shows the order text; nothing is sent |
| Amir cannot submit by 21:00 | Everything ready by 14:00; he submits from his phone |
