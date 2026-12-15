# syntax=docker/dockerfile:1

# Degeneric API container for Google Cloud Run.
# Build from the repository root:
#   docker build -t degeneric-api .
# Run locally:
#   docker run --rm -p 8080:8080 -e CORS_ORIGINS=http://localhost:3000 degeneric-api

FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# Install the exact locked workspace dependencies, including both local packages.
COPY pyproject.toml uv.lock ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY packages/schemas/pyproject.toml packages/schemas/pyproject.toml
COPY apps/api/src apps/api/src
COPY packages/schemas/src packages/schemas/src

RUN uv sync --locked --no-dev

FROM python:3.12-slim-bookworm AS runtime

# TRUST_PROXY_HEADERS=true is for the direct Cloud Run run.app front end, which
# appends the real peer as the last X-Forwarded-For entry. Use false when the
# container is exposed directly. CHROMIUM_SANDBOX stays false until sandboxed
# launch has been verified on Linux; see docs/WEB_DEPLOYMENT.md.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    APP_ENV=production \
    LOG_LEVEL=INFO \
    ALLOW_PRIVATE_NETWORK=false \
    INGESTION_MAX_WORKERS=1 \
    INGESTION_MAX_QUEUE=4 \
    INGESTION_STORAGE_DIR=/tmp/degeneric \
    SCREENSHOT_MAX_WORKERS=1 \
    SCREENSHOT_MAX_QUEUE=4 \
    TRUST_PROXY_HEADERS=true \
    CHROMIUM_SANDBOX=false \
    PORT=8080

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /app /app

# Install only Chromium's headless shell and the Linux libraries it needs.
# The renderer always runs with headless=True. tini forwards signals and reaps
# Chromium child processes.
RUN playwright install --with-deps --only-shell chromium \
    && apt-get update \
    && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system degeneric \
    && useradd --system --gid degeneric --home-dir /home/degeneric --create-home degeneric \
    && mkdir -p /tmp/degeneric /home/degeneric/.cache \
    && chown -R degeneric:degeneric /tmp/degeneric /home/degeneric \
    && chmod -R a+rX /ms-playwright /app

USER degeneric
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["sh", "-c", "exec uvicorn degeneric_api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
