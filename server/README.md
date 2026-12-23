# server/

The Silah FastAPI app. `scripts/deploy.sh` deploys it.

Run locally with no cloud: `OFFLINE=1 uv run uvicorn server.app:app --port 8080`. The image is built from the root `Dockerfile` by `scripts/deploy.sh`.

Routes:
- `/s/<n>`: the one-page shop for sticker n. Writes a `scan` event, and a `lang` event when the visitor chose a language.
- `/o/<n>?i=<product>:<count>,<product>:<count>`: the tap, for up to six products with 1 to 20 of each; `/o/<n>?p=<product>` is one of one product (the shop without JavaScript). A list with anything wrong in it is refused, never guessed. One order is one tap. A real sticker writes a `tap` event with a new order code and redirects to the seller's own WhatsApp (`wa.me`) with the Arabic order text; the number appears only in that redirect. Sticker `000` shows the sample order page, whose WhatsApp link holds no number. `c=<order code>` with the server's signature for this visitor (`s=`) is the same order again (another language, a reload), so it is not a second tap; any other code is ignored. A prefetch, or a tap over a limit, is shown but never counted.
- `/seller/<token>`: the seller's private page (token from the private registry): her Silah messages, newest first, and three answers each (reached me, I replied, sold), written as `confirm` events.
- `/api/live`: counts only (docs/CONTRACT.md section 5), cached 10 seconds.
- `/team`: mark a teammate's phone with the presenter code, so its events are never counted.
- `/api/agent/tools/*`: the phone agent's five tools (`server/agent_tools.py`), behind a key and a signed token for each call. `POST /api/orders`, `/o/<order code>`, `/r/<token>`: a basic-phone seller's orders, the buyer's order page and the Runner's page.
- `/stage`: the hall screen (`server/stage.py`), a labelled rehearsal, or with a key after the `#` one seller's live call after `python -m server.stage open ... --she-agreed`. `/api/stage` is its feed and answers 404 to anything without that key.
- `/ready`: 503 while the private records cannot be read, for an uptime check. `HEAD` is answered on every public page and never counted.
- `/twin`; `/ship-quote` (404 unless `SILAH_SHIP_QUOTE=1`); `/`, `/sellers`, `/version.json`, `/healthz`; static files from `dist/site/` when it exists, else `web/`.

Events (`server/events.py`): one JSON file per event in `gs://$SILAH_EVENTS_BUCKET/events/<date>/`, or `var/events/` with `OFFLINE=1`. A failed write never stops a page. The real funnel: `uv run python -m funnel.live`.
