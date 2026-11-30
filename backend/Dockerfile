# syntax=docker/dockerfile:1.7

FROM python:3.12-slim-bookworm AS builder

COPY --from=ghcr.io/astral-sh/uv:0.6.12 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra inference --no-install-project

COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
RUN uv sync --frozen --no-dev --extra inference --no-editable


FROM python:3.12-slim-bookworm AS runtime

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HEH_ENV=staging \
    HEH_API_HOST=0.0.0.0 \
    HEH_API_PORT=8000

RUN groupadd --gid 10001 heh \
    && useradd --uid 10001 --gid heh --shell /usr/sbin/nologin --create-home heh

WORKDIR /app

COPY --from=builder --chown=heh:heh /app/.venv /app/.venv
COPY --from=builder --chown=heh:heh /app/src /app/src
COPY --from=builder --chown=heh:heh /app/alembic.ini /app/alembic.ini
COPY --from=builder --chown=heh:heh /app/alembic /app/alembic

USER heh

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('HEH_API_PORT', '8000') + '/api/v1/health/live', timeout=2)"]

CMD ["python", "-m", "heh_api"]
