# Requirements board: Silah (Track 2)

Status on **13 December 2026**, read from the repository and the organisers' emails of 10 December. Owners edit their own rows and add a dated line in `coordination/lane-N.md`. Status words: `DONE`, `DOING`, `TODO`, `BLOCKED`.

## Milestone 3 (pass or fail, closes 15 December 23:59 UAE time)

| # | Requirement | Owner | Status | Evidence or next step |
|---|---|---|---|---|
| M3.1 | Working core | Lane 1 Amir, Lane 4 Syed | DONE for stand-in | `/s/000` shop page, order tap, Arabic order text; voice to shop (`python -m onboard make/readback/approve`); seller's morning line files in `data/morning/S-00/`. Real stickers answer 503 until WP-13 unit 3 (wa.me). Gates pass on main |
| M3.2 | At least 2 real people tried it themselves | Lane 5 Piyusha, with Lanes 3, 4 | TODO | Zero recorded. Aim for 4: 2 visitors and 2 sellers. See `TEST-PLAN.md` |
| M3.3 | Short recording of the core being used | Lane 5 Piyusha | TODO | Screen recording of a tester scanning sticker 000 and tapping to order; or a seller hearing her shop read back |
| M3.4 | Written feedback from each tester: who they are and how they relate to the problem | Lane 5 Piyusha | TODO | `FEEDBACK-FORM.md` |
| M3.5 | Testers anywhere (organisers, 13 December); Al Dhafra or target users stronger | Lane 5 Piyusha | TODO | Target: at least one seller (dates, food, crafts) who sells at a festival, market or from home |
| M3.6 | Repository public | Lane 1 Amir | DONE | Public on GitHub |
| M3.7 | Every commit from a registered team member | Lane 1 Amir | DOING | Check `git log --format='%an %ae' \| sort -u`; leave ImgBot #1 unmerged |
| M3.8 | Simulations and stand-ins stated | Lane 4 Syed | DONE | S-00 and its funnel counts are labelled simulated (`data/funnel.json`, `data/morning/`) |
| M3.9 | Libraries listed | Lane 1 Amir | DONE | `LIBRARIES.md` |
| M3.10 | Submitted on the dashboard | Lane 1 Amir | TODO | `SUBMISSION.md`. Target 15 December 21:00 |

## Final freeze (19 December 23:59 UAE time)

| # | Requirement | Owner | Status | Evidence or next step |
|---|---|---|---|---|
| F.1 | Licence chosen before the freeze | Lane 1 Amir | TODO | `LICENSE-PENDING.md` recommends MIT |
| F.2 | Freeze; later changes in clearly dated commits | Lane 1 Amir | TODO | Tag `final-2026-12-19` |
| F.3 | Partnership bonus: an email or letter from an entity serving Al Dhafra, specific to Silah | Lane 5 Piyusha | TODO | Separate from Saqi's; one per repository |
| F.4 | Real stickers open the seller's WhatsApp (WP-13 unit 3) | Lane 4 Syed | TODO | Only with a real seller who agreed |
| F.5 | Seller's morning line text checked by a native Arabic speaker | Lane 5 Piyusha | TODO | `text_checked_by_role` filled in `data/morning/` |
| F.6 | Presenter page for voice to shop at the stall | Lane 4 Syed | TODO | Not needed for Milestone 3; a teammate runs the command |
| F.7 | Seller line by phone (`AGENT.md`) | Lane 4 Syed, Lane 2 Mustafo | TODO | Optional. Needs a route from Lane 4 and Amir's yes to create the agent |
| F.8 | Pitch and demo for Liwa, 26 December (Track 2 day) | Lane 5 Piyusha | TODO | After 19 December |

## What does not count

- A teammate testing it, or a tester watching us.
- Simulated agent tests.
- A tap counted as an order. Only an order the seller confirms counts.
