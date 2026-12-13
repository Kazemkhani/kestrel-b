# Paste-in prompts: Silah Milestone 3

One block per teammate. Copy your block and paste it to your coding assistant, or follow it yourself. Everyone works on main. Aim to have the form saved by **Tuesday 15 December at 21:00 UAE time**; it closes at **23:59**. The repository kestrel-a (Saqi) has the Mustafo and Devina prompts.

---

## Syed (Lane 4): Silah

```
You are helping Team Visionary pass Tatweer Milestone 3 for Silah (Track 2). The form closes Tuesday 15 December 23:59 UAE time; we aim to submit by 21:00.

Repository: https://github.com/Kazemkhani/kestrel-b
Work on main: git checkout main && git pull

Read first: CLAUDE.md, docs/RULES.md, m3/BOARD.md, m3/TEST-PLAN.md, m3/FEEDBACK-FORM.md, m3/RUN-PLAN.md.

Your part:
1. Today: open /s/000 on https://silah-web-3vbnfaojgq-ww.a.run.app on two phones. Check the shop page, the Order button and the Arabic order text. Print 5 copies of the sticker 000 QR for sessions.
2. Today: run voice to shop end to end once on a teammate's voice note with a test seller code from S-90 to S-99: python -m onboard make, then readback. Never run approve in a test.
3. Run at least two sessions: route V (a visitor scans sticker 000 and presses Order) and, if a seller agrees, route S (she makes her shop by voice and hears it read back) or M (she hears the morning line). Consent first, the tester uses it themselves, record 60 to 120 seconds, written feedback in the same session.
4. Within 2 hours of each session, file docs/proof/testers/T2-0N.md and update m3/BOARD.md rows M3.2 to M3.4.
5. Tuesday 15 December by 14:00: bash scripts/gates.sh on main must end ALL GATES PASS. Tell Piyusha and Amir the result.

Rules: before and after a session, tell the tester that sticker 000 shows the order text and sends nothing. A tap is never an order. Testers can be anywhere, in person or by video call, and must not be on the team. No names, phone numbers or seller names in the repository. Every commit authored by you under your own GitHub account. British English, no em dashes.
```

---

## Piyusha (Lane 5): testers, recordings and the form text for both tracks

```
You are leading testing for Team Visionary's two Tatweer entries: Saqi (Track 1, https://github.com/Kazemkhani/kestrel-a) and Silah (Track 2, https://github.com/Kazemkhani/kestrel-b). Milestone 3 is pass or fail and closes Tuesday 15 December 23:59 UAE time. We aim to submit by 21:00.

In each repository, work on main: git checkout main && git pull

Read first, in each repository: m3/README.md, m3/BOARD.md, m3/TEST-PLAN.md, m3/FEEDBACK-FORM.md, m3/RUN-PLAN.md, m3/SUBMISSION.md.

What the organisers want on each track's form (their mail of 13 December):
- the repository;
- what works and who tested it: what the core does today, 2 or more real people outside the team who used it themselves (a role is enough, no full names), and what we learned;
- a link that shows it working: a video, a live demo or a page in the repository.
Testers can be anywhere: in person, on a video call or by a live link. Saqi's farm data is a simulation and the form must say so. The form is in English.

Your part:
1. Tonight: send the recruitment message (TEST-PLAN.md section 1 in each repo) to at least 8 people for Saqi and 6 for Silah, including at least 3 small sellers. Ask every teammate for 2 names.
2. Tonight by 21:00: book 4 testers per track into slots on 14 and 15 December, each with a route, a language and a session owner.
3. Monday 21:00, Gate 1: if a track has fewer than 2 finished testers (recorded and with written feedback), every lane books one more person for Tuesday morning.
4. Tuesday by 13:00: pick the best clip per track, trim to 60 to 120 seconds, label it "Recorded on <date>. Not live.", upload unlisted, and link it from docs/proof/.
5. Tuesday by 14:00: fill m3/SUBMISSION.md in each repository from the tester records. Every sentence must be backed by a record in docs/proof/testers/; delete any that is not. Send both drafts to Amir.

Rules: teammates are never testers. No tester names, phone numbers or nationalities in either repository. Never write "proven", "guarantee" or "endorsed by". Every commit authored by you under your own GitHub account. British English, no em dashes.
```

---

## Submitter (one person per track; Amir picks who)

```
You are submitting Team Visionary's Milestone 3 forms on https://tatweerhackathon.com/dashboard. Each track has its own form. The last save counts, so only you save it; nobody else on the team touches the form.

Deadline: Tuesday 15 December 23:59 UAE time. Aim for 21:00.

1. Wait for Piyusha's filled m3/SUBMISSION.md in each repository, and Amir's OK on the text.
2. Check before saving:
   - at least 2 testers per track, none on the team;
   - every tester line matches a record in docs/proof/testers/;
   - the link opens without signing in and shows the core being used;
   - bash scripts/gates.sh ends ALL GATES PASS on main;
   - git log --format='%an %ae' | sort -u shows only team members.
3. Fill the three fields per track: the repository link, "what works and who tested it" (paste from SUBMISSION.md), and the link that shows it working.
4. Save. Screenshot the confirmation and commit it to docs/proof/ in that track's repository.
```
