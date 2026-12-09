# Silah (صِلة, the tie)

A numbered sticker that lets a festival visitor order again from the seller they met, on the seller's own WhatsApp.

Silah connects. It does not sell, deliver or take payment.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## Run it

```
uv sync                                              # Python 3.12, versions pinned in uv.lock
OFFLINE=1 uv run uvicorn server.app:app --port 8080  # then open http://localhost:8080/s/000
bash scripts/gates.sh                                # every check; last line ALL GATES PASS
```

Sticker `000` is never printed. It always shows the invented seller S-00, labelled STAND-IN DATA, NOT A RESULT, and its order button shows the Arabic order text instead of opening WhatsApp.

## Where things are

- `docs/CONTRACT.md`: the frozen data contract, version 1. Read it before writing any JSON.
- `docs/RULES.md`: one word per idea, and the sentences we never say. Gate G8 reads it.
- `docs/LANES.md`: who owns which folder.
- `docs/SOURCES.md`: credits and licences, each with the date its terms were read.

## Licence

Not yet chosen by the team leader: see `LICENSE-PENDING.md`. Every submission is open sourced.

`vendor/` holds unmodified third-party files, each with its licence text beside it. Python libraries come in as pinned packages (`uv.lock`).

All code is new, written in this repository during the hackathon.
