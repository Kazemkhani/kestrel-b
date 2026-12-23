# Deploying Silah (WP-04)

Silah runs on Google Cloud Run as one service, `silah-web`, deployed only by `bash scripts/deploy.sh`.

**FROZEN: the service name, region and project of silah-web are printed inside the stickers. Never rename, move or delete this service.**

| What           | Value                                                                                                |
| -------------- | ---------------------------------------------------------------------------------------------------- |
| Project ID     | `tatweer-visionary-7595` (on the team's credits billing account; the account ID is not written here) |
| Region         | `me-central1` (Doha)                                                                                 |
| Service        | `silah-web`                                                                                          |
| URL            | `https://silah-web-3vbnfaojgq-ww.a.run.app` (as `gcloud run services describe` prints it; Cloud Run also answers the same service at `https://silah-web-662223463310.me-central1.run.app`)                                                                                          |
| Image registry | `me-central1-docker.pkg.dev/tatweer-visionary-7595/tatweer/silah-web:<commit>`                       |

## Why me-central1

`me-central1` (Doha) is the nearest Google Cloud region to Liwa and Abu Dhabi. On 10 Dec 2026 it offered all three things Silah needs for this project: Cloud Run (`gcloud run regions list`), Artifact Registry (the `tatweer` repository was created there) and Secret Manager (`gcloud secrets locations list`). `europe-west1` was not needed.

## Deploy

```
bash scripts/deploy.sh                    # MIN_INSTANCES=1 (default): one instance is always warm
MIN_INSTANCES=0 bash scripts/deploy.sh    # let it sleep when nobody visits, see the calendar
DRY_RUN=1 bash scripts/deploy.sh          # prints every step; ends "DRY RUN OK, nothing deployed"
```

The script refuses a dirty working tree and an unpushed commit, runs `bash scripts/gates.sh` and stops unless its last line is `ALL GATES PASS`, runs `scripts/build.py`, builds the image with Cloud Build (service account `cloud-build`), deploys it, and then checks what is actually served: `/version.json` (the commit), every file of `dist/site/` byte for byte (SHA-256), `/s/000` in Arabic and English, the demo-order page, `404` for an unknown sticker, the response headers, the visitor cookie (`Secure`, `HttpOnly`), and the three key pages in Chrome at phone size with no console error. Cloud Run reserves URL paths ending in `z`, so `/healthz` is answered by Google's front end with a 404 and never reaches the app on the cloud; it still works on a laptop. The last line is `DEPLOYED <commit> <url>` or `DEPLOY FAILED: <step>`. Logs are in `var/deploy/` (gitignored). The service URL never changes on a redeploy: Cloud Run keeps the address for as long as the service exists, and the script fails if the URL it reads back differs from the frozen one.

Settings applied on every deploy: minimum instances 1 (or `MIN_INSTANCES`), **maximum instances 1** (rate limits, visitor counts and the catalogue cache live in memory), 512 MiB, 1 vCPU, concurrency 40, timeout 30 s, unauthenticated access (every route is a public page; the app's own routes decide what each shows), environment variables `GOOGLE_CLOUD_PROJECT`, `RUN_REGION`, `SILAH_PRIVATE_BUCKET`, `SILAH_EVENTS_BUCKET` (and `VERTEX_*` only if set in the shell), and the secret `silah-visitor-key` mounted as `SILAH_VISITOR_KEY`. `OFFLINE` is never set on the cloud. The ElevenLabs key never goes to the cloud: the audio is pre-made.

## Slow translation

A seller's shop by phone needs one live model call: six translations of her Arabic, which can take up to 30 seconds. Cloud Run ends a request at 30 seconds and the agent's tool gives up at 30. So the server waits **22 seconds** for the translation and then goes on without it (`TRANSLATE_SECONDS` in `server/agent_tools.py`). Her shop goes ahead in Arabic, the tool's answer says so, and the agent tells her so. If she corrects anything, the next draft tries the translation again.

We chose this over a longer request. Raising the limit means changing Cloud Run and the live ElevenLabs agent together, and if only one changes the call breaks in the middle; it also leaves her on a silent line for longer. We chose it over translating after the answer because Cloud Run slows a service down between requests, so work left running may never finish. A test (`tests/phone/test_languages_told.py`) reads both limits from their own files and fails if the wait gets too close to either.

**The spending cap.** Each translation is written to `var/costs/voice-to-shop.jsonl` before it starts, at the most it could cost, and corrected afterwards. The image's user may write in that one folder. If the line cannot be written, no paid call is made and the shop goes ahead in Arabic. The folder lives as long as the running instance, so the USD 20 cap holds per instance; there is never more than one instance, and the agent takes at most 30 calls a day. A project-wide ceiling is the budget alert below.

## Roll back

Every deploy is a new revision; the previous ones keep their images.

```
gcloud run revisions list --service silah-web --region me-central1 --project tatweer-visionary-7595
gcloud run services update-traffic silah-web --to-revisions <revision>=100 --region me-central1 --project tatweer-visionary-7595
```

The next `scripts/deploy.sh` sends all traffic to the new revision again. A rollback never changes the URL.

## Minimum-instance calendar

Since 23 December 2026 every deploy, from the workflow or from a laptop, sets 1, so a scan does not wait for a cold start and no merge can undo it. After the final, set it to 0 without a redeploy, and change the default in `scripts/deploy.sh` and the workflow if it should stay so:

```
gcloud run services update silah-web --min-instances 0 --region me-central1 --project tatweer-visionary-7595
```

## Cloud set-up record (10 Dec 2026)

- Project `tatweer-visionary-7595` created and linked to the credits billing account.
- APIs enabled: Cloud Run, Artifact Registry, Cloud Build, Secret Manager, Cloud Storage, IAM (for the service accounts), Cloud Billing Budgets (for the alert). Earth Engine and Vertex AI are not enabled yet.
- Service accounts: `silah-run` (Silah's runtime: Storage Object Viewer on `<project>-silah-private`, Storage Object Creator on `<project>-silah-events`, Secret Manager Secret Accessor on `silah-visitor-key`, nothing at project level); `saqi-run` (Saqi's runtime, no roles); `cloud-build` (Logs Writer on the project, Artifact Registry Writer on the `tatweer` repository, Storage Object Viewer on the Cloud Build source bucket).
- Buckets, all private, uniform access, public access prevention on, in `me-central1`: `tatweer-visionary-7595-silah-private`, `tatweer-visionary-7595-silah-events`, and `tatweer-visionary-7595_cloudbuild` (build sources, deleted after 7 days). `<project>-saqi-exports` is not created yet (Lane 2, with Earth Engine).
- Secret `silah-visitor-key`: a random 256-bit value generated straight into Secret Manager, never shown or written anywhere. No `presenter-code` secret yet; when Amir creates it, the deploy mounts it as `PRESENTER_CODE` (grant `silah-run` Secret Accessor on it first).
- Budget alert on the project: USD 30 a month, measured before credits (so it fires on real use even while the credits pay), notices at 50%, 90% and 100%.
- Log retention of the `_Default` log bucket: 1 day (the shortest allowed). Cloud Run's request logs hold client IP addresses; they are never read, exported or used.

## When storage is slow, down or shared by two servers

All storage goes through `server/cloud.py`: one client, at most a few seconds for each request, and conditional writes. `tests/reliability/` runs it, with the real Google library, against a stand-in bucket that enforces roles. It has not yet been run against the real bucket.

- **A brief fault:** a shop and the registry are shown from the last good copy, for an hour at most. So a shop closed during a fault can stay open for up to an hour. A shop never read since the start shows the apology, and opens as soon as storage is back.
- **Slow storage:** a page waits about a second for a newer copy, and a quarter of a second for its own event to be stored, then goes on. When the server stops it first finishes the events still being written.
- **Two servers at once** (every deploy overlaps two): an answer, an order, a runner's step, a call note or a shop is written only over the version it was decided on. If another process wrote first, the change is decided again from the new version. The limits in memory (three orders a minute, and the like) are counted by each process, so during the overlap a visitor may get a little more than the limit.
- **For an uptime check:** `/ready` answers 503 while the registry cannot be read. A storage failure leaves one line in the log with the kind of fault and no value. No uptime check or alert exists yet.

## Open

- On 23 December 2026 `silah-run` could read the private bucket but not write to it, and could write events but not list them. So a phone shop, an order or an answer could not be saved, and `/api/live` lost its counts on a restart. Until its roles are changed and a full rehearsal passes, `JUDGES.md` section 1 stays as it is.
- Buyers' details are deleted when somebody opens a shop or order page after their day (`server/orders.py`). A storage lifecycle rule on `buyers/` and `drafts/` (age 22 days) would delete them with no visit at all. It is a cloud change and is not made yet. The role that lets `silah-run` write must also let it delete (`storage.objects.delete`), or nothing is deleted. Do not open the order form to real buyers before both are checked.
- The agent in ElevenLabs is not updated by a deploy. `python3 m3/tools/agentctl.py create --yes` sends it the instructions and tools in `m3/`, with Amir's yes, and the nine personas must then be run again.
- The translation behind a phone shop also needs Vertex AI enabled in this project and a role for `silah-run`. Without them her shop goes ahead in Arabic only, and the agent tells her so.

## Deploys (first two; later ones are in the service's own revision list)

| Date | Commit | Who | Result |
| ---- | ------ | --- | ------ |
| 2026-12-10 | `fd93d89` | AI session (Lane 1, Amir's go-ahead) | DEPLOY FAILED: served checks (the script's own checks: `/healthz` is reserved by Cloud Run; the cookie check reused a cookie). The service did start and serve |
| 2026-12-10 | `1b30f56` | AI session (Lane 1, Amir's go-ahead) | `DEPLOYED 1b30f56b18baf43fcc0436255c6fde344985b160 https://silah-web-3vbnfaojgq-ww.a.run.app`; same URL as the first deploy |
