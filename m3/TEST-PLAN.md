# Test plan: real people trying Silah

Goal: by **15 December 2026, 21:00 UAE time**, at least **2 real people** have tried Silah themselves, each with a recording and written feedback. Aim for **4 booked**: 2 visitors and 2 sellers, because a seller tester is stronger and some people will cancel.

## 1. Who counts

| Counts | Does not count |
|---|---|
| Anyone outside the team, anywhere | A teammate |
| Strongest: a seller who sells dates, food, perfume or crafts at a festival, market, stall or from home, especially in Al Dhafra | Someone who only watched |
| Strong: someone who has bought from a festival or market stall and wanted to buy again | A simulated agent test |
| Fine: anyone, anywhere, who buys from small sellers on WhatsApp | Someone whose session left no record |

The organisers wrote on 13 December that testers can be anywhere, and can test in person, on a video call or by a live link.

### Where to find them

1. Home sellers in the team's families and friends (many sell food or perfume on WhatsApp). Ask through the person you know.
2. Stall holders at markets the team can reach this week, through someone who knows them.
3. Visitors: anyone, anywhere, who has bought at a festival or market.

**Recruitment message** (send it yourself, to someone you know):

> Hi, I'm on a student team in the Tatweer Hackathon. We built Silah: a numbered sticker on a seller's product lets a customer order again later on the seller's own WhatsApp. Could you try it for 5 minutes, in person or on a video call, and tell us honestly what you think? We record only if you agree, and we never publish your name or number.

Arabic (machine translated, not yet checked by a native speaker):

> مرحباً، أنا ضمن فريق طلابي في هاكاثون تطوير. صنعنا "صِلة": ملصق مرقّم على منتج البائع يتيح للزبون أن يطلب منه مرة أخرى لاحقاً عبر واتساب البائع نفسه. هل يمكنك تجربته لخمس دقائق، شخصياً أو بمكالمة فيديو، وتخبرنا برأيك بصراحة؟ لا نسجّل إلا بموافقتك، ولا ننشر اسمك أو رقمك.

## 2. What each tester tries

| Route | Tester | What they do | Needs |
|---|---|---|---|
| **V. Visitor, in person or video call** | Visitor | Scans the printed sticker 000 QR (or opens `/s/000` on the deployed site) on their own phone, reads the shop, taps to order, reads the Arabic order message it prepares | A printed sticker 000 QR or the link; the tester's phone |
| **S. Seller, voice to shop** | Seller | Records a short voice note in Arabic about what she sells and her prices, on her own phone. A teammate runs `python -m onboard make` on it, then reads back (or plays) the Arabic read-back; she says yes or corrects it | A teammate with the repository, `ELEVENLABS_API_KEY` and Vertex access; her consent to use the note |
| **M. Seller, morning line** | Seller | Hears or reads the seller's morning line for S-00 (`data/morning/S-00/<date>.json`), and says whether she would want it every morning and what she would reply | The file, read aloud in Arabic or shown |

Route V shows the visitor side end to end. Route S is the strongest seller test: she speaks, Silah makes her shop, she hears it and approves. Do not publish her shop: she says yes or no aloud, and nobody runs `approve`. The draft stays in `var/` on the teammate's laptop and is deleted after the hackathon, unless she asks for a real shop.

Important wording: the order button on sticker 000 shows the Arabic order text instead of opening WhatsApp. Tell the tester so; never claim a message was sent to a real seller.

## 3. Consent, before anything else

> This is a student prototype for the Tatweer Hackathon. Sticker 000 shows an invented seller, not a real shop. With your agreement we record this session: [your screen / your voice note]. We use the recording only for the hackathon judges. We never publish your name, face, voice or phone number unless you ask us to. You can stop at any time. Do you agree to try it and to be recorded?

Arabic (machine translated, not yet checked by a native speaker):

> هذا نموذج أولي من فريق طلابي في هاكاثون تطوير. الملصق 000 يعرض بائعاً متخيَّلاً وليس متجراً حقيقياً. بموافقتك نسجّل هذه الجلسة: [شاشتك / رسالتك الصوتية]. نستخدم التسجيل للحكّام فقط. لا ننشر اسمك ولا وجهك ولا صوتك ولا رقم هاتفك إلا إذا طلبت ذلك. يمكنك التوقف في أي وقت. هل توافق على التجربة والتسجيل؟

For route S, also ask: "May we keep your voice note for this test only, and delete it after the hackathon?" Note the answer.

## 4. Session scripts (10 minutes)

**Visitor (route V)**
1. Ask who they are and when they last bought from a stall or a home seller, and whether they ever wanted to buy from that seller again.
2. Hand over the sticker or link: "Imagine you bought dates from this seller at the festival last week. Order again." Then stop talking.
3. Watch: did they understand it is the same seller; did they find the order button; did they understand the order message.
4. Debrief: Would you scan this at home? What would stop you? Would you prefer to message the seller directly? What was confusing?
5. Written feedback (`FEEDBACK-FORM.md`).

**Seller (route S)**
1. Ask what she sells, where, and how customers find her again after a festival or market.
2. "Tell us in a voice note what you sell and your prices, as you would tell a customer." She records on her own phone and sends it to the session owner.
3. Session owner runs `uv run python -m onboard make --seller S-90 --audio <note> --market-en "..." --market-ar "..." --town "..." --stall-kind food` (codes S-90 to S-99 are test sellers, never published), then `uv run python -m onboard readback --seller S-90`. Never run `approve` in a test session.
4. Read back or play the Arabic read-back to her. Ask: is this right? Would you approve it?
5. Debrief: Would you put numbered stickers on your products? What would you want to know each morning? Would you trust customers' orders coming on your WhatsApp?
6. Written feedback.

## 5. Recording

- **Route V**: screen record the tester's phone with audio, or film hands and screen. No faces, no notifications, no phone numbers.
- **Route S**: screen record the teammate's laptop running `make` and `readback`, with the read-back audio playing and her yes heard, only with her consent. Do not show her phone number.
- 60 to 120 seconds, labelled "Recorded on <date>. Not live. Seller S-00: STAND-IN DATA, NOT A RESULT." (route V) or "Test seller, not published" (route S).
- Upload unlisted to the team Drive folder or YouTube. Never commit video. Never commit her voice note.

## 6. Privacy

- Tester codes `T2-01`, `T2-02` and so on.
- In the repository: code, role, town, language, route, date, link, feedback without name. Never a seller's name, shop name, phone number or nationality.
- Voice notes and test drafts stay in `var/` (gitignored) and are deleted after the hackathon unless she asked for a real shop.
- Names and signatures only on the dashboard copy, and only if the tester agreed.

## 7. Filing a session (same day)

1. Copy Part B of `FEEDBACK-FORM.md` into `docs/proof/testers/T2-0N.md` through Lane 5.
2. Add the recording link and the written feedback.
3. Update rows M3.2 to M3.5 in `m3/BOARD.md`.
4. Line in `coordination/lane-N.md`: `2026-12-14 17:00 TO ALL: T2-01 done, route S, recorded, feedback filed.`
5. `bash scripts/gates.sh` before pushing.

## 8. What we write, and never write

| We write | We never write |
|---|---|
| "Two people tried Silah themselves: a home food seller in [town] made her shop by voice and heard it read back; a visitor in [town] scanned the stand-in sticker and tapped to order." | "Sellers are using Silah" |
| "The order button on the stand-in shows the order text; no message was sent" | "Orders received" from a test |
| Their words, quoted | Any repeat-order rate. Say after-24h enquiries, and only as the seller confirms them |
