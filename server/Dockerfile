# Silah on Cloud Run. Build from the repository root:
#   docker build -f server/Dockerfile -t silah-web .
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY server/ server/
COPY contract/ contract/
COPY funnel/ funnel/
COPY web/ web/
COPY data/ data/
COPY fixtures/bundle/ fixtures/bundle/

ENV PORT=8080
CMD ["sh", "-c", "uv run --frozen --no-dev uvicorn server.app:app --host 0.0.0.0 --port ${PORT}"]
