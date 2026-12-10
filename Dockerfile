# syntax=docker/dockerfile:1
#
# garmin-mcp in a container: the dashboard, the login CLI and the MCP server.
# Tokens and the dashboard cache live in a bind-mounted /data, never in the image.
# Base images are pinned by digest; Dependabot keeps them current.

# --- Dashboard UI -------------------------------------------------------------
FROM node:25-alpine@sha256:bdf2cca6fe3dabd014ea60163eca3f0f7015fbd5c7ee1b0e9ccb4ced6eb02ef4 AS ui
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
# vite.config.ts writes to ../src/garmin_mcp/dashboard/static
RUN npm run build

# --- Python environment -------------------------------------------------------
FROM ghcr.io/astral-sh/uv:0.11.31@sha256:ecd4de2f060c64bea0ff8ecb182ddf46ba3fcccdc8a60cfdbaf20d1a047d7437 AS uv

FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
COPY --from=ui /src/garmin_mcp/dashboard/static ./src/garmin_mcp/dashboard/static
RUN uv sync --locked --no-dev --no-editable

# --- Runtime ------------------------------------------------------------------
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
LABEL org.opencontainers.image.title="garmin-mcp" \
      org.opencontainers.image.description="Local-first Garmin Connect MCP server and analytics dashboard" \
      org.opencontainers.image.source="https://github.com/agogte/garmin_mcp" \
      org.opencontainers.image.licenses="MIT"

COPY --from=build /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    GARMIN_TOKEN_DIR=/data/tokens \
    GARMIN_CACHE_DIR=/data/cache \
    GARMIN_DASHBOARD_HOST=0.0.0.0 \
    GARMIN_DASHBOARD_PORT=8765

USER 1000:1000
EXPOSE 8765
CMD ["garmin-dashboard", "--no-open"]
