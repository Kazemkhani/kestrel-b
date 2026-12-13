# Milestone 3 submission draft: Silah (Track 2, Community)

Lane 5 fills the brackets from `docs/proof/testers/` on 15 December; Lane 1 checks every sentence against a record and submits. Delete any sentence a record does not back.

The dashboard form has three fields, in English: (1) the repository; (2) what works and who tested it, where the Working core, Who tried it and What we learned paragraphs go; (3) a link that shows it working, where the Recording link goes, with the live demo as a second link.

---

**Project:** Silah. Team Visionary. Track 2, Community.

**Repository:** https://github.com/Kazemkhani/kestrel-b (public)

**Working core.** A numbered sticker on a seller's product lets a visitor order again later, on the seller's own WhatsApp. Scanning the sticker opens the seller's shop page; Order prepares an Arabic message with an order code. Sellers make their shop by voice: an Arabic voice note becomes a catalogue, read back to them, published only after they approve. Each morning the seller gets a short line on what her stickers did. Silah connects; it does not sell, deliver or take payment. The demonstration uses invented seller S-00 on sticker 000: STAND-IN DATA, NOT A RESULT. Its order button shows the order text and sends nothing. Libraries are in `LIBRARIES.md`; models in `docs/MODELS.md`.

**Who tried it.** [N] people tried Silah themselves between [date] and [date]:

- [T2-01]: [role, town, in their words], [route: for example "a seller made her shop by voice and heard it read back"], [in person / video call].
- [T2-02]: [role, town], [route], [in person / video call].

**Recording.** [link] Recorded on [date]. Not live. It shows [what].

**Written feedback.** Kept in the repository, in `docs/proof/testers/`: one record per tester, in their own words, saying who they are and how they relate to buying from or selling as a small seller. Names appear only where the tester agreed.

**What we learned and will change before 19 December.** [one or two sentences from the records]

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

---

## Checklist before pressing submit (Lane 1)

- [ ] At least 2 testers, none on the team (anywhere is fine)
- [ ] Each has written feedback saying who they are and how they relate to the problem
- [ ] At least one recording, dated, no phone number or seller name visible
- [ ] No claim that a message reached a real seller from sticker 000
- [ ] No tap counted as an order
- [ ] `bash scripts/gates.sh` ends ALL GATES PASS on main
- [ ] `git log --format='%an %ae' | sort -u` shows only team members
- [ ] Confirmation screenshot in `docs/proof/`
