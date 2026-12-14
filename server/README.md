# server/

The Silah FastAPI app. Owner: Lane 4 (Silah builder) from the commit after WP-02 part A; Lane 1 deploys it (WP-04).

Run locally with no cloud: `OFFLINE=1 uv run uvicorn server.app:app --port 8080`. The image is built from the root `Dockerfile` by `scripts/deploy.sh`.

Routes: `/healthz`; static files from `dist/site/` when it exists, else `web/`. WP-13 adds `/s/<n>` and `/o/<n>`.
