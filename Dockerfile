# Silah on Cloud Run (WP-04). Built by scripts/deploy.sh with Cloud Build from the
# repository root after scripts/build.py has written dist/site/ (with version.json).
# Only the folders below enter the image; .dockerignore and .gcloudignore keep
# private/, var/, .env files and everything else out of the upload.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_NO_CACHE=1 PORT=8080
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY server/ server/
COPY shipping/ shipping/
COPY contract/ contract/
COPY funnel/ funnel/
COPY onboard/ onboard/
COPY web/ web/
COPY data/ data/
COPY fixtures/bundle/ fixtures/bundle/
COPY dist/site/ dist/site/

# Run as a user that cannot write the application files. The one exception is var/costs/, the cost log of the
# translation calls (onboard/providers.py): if it cannot be written, no paid call is made.
RUN useradd --system --no-create-home --uid 10001 silah \
  && mkdir -p var/costs && chown silah var/costs && chmod 700 var/costs
USER silah

# --no-server-header: the response does not name the server software.
# --proxy-headers: Cloud Run terminates TLS, so the scheme comes from X-Forwarded-Proto.
CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
