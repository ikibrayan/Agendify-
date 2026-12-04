# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Base: Python + uv + usuario no-root
# ---------------------------------------------------------------------------
FROM python:3.14-slim AS base

# Ref: https://docs.astral.sh/uv/guides/integration/docker/
# El entorno virtual vive en /opt/venv (fuera de /app) para que montar el
# código como volumen en desarrollo no lo oculte.
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/

# UID/GID configurables para que coincidan con el usuario del host
# cuando el código se monta como volumen en desarrollo.
ARG UID=1000
ARG GID=1000
RUN groupadd --gid "${GID}" app \
    && useradd --uid "${UID}" --gid app --create-home --shell /bin/bash app

WORKDIR /app

# ---------------------------------------------------------------------------
# Desarrollo: incluye dependencias de dev (pytest, ruff, mypy, ty, coverage)
# ---------------------------------------------------------------------------
FROM base AS dev

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project

COPY --chown=app:app . /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen

USER app

EXPOSE 8000

CMD ["fastapi", "dev", "--host", "0.0.0.0", "--port", "8000"]

# ---------------------------------------------------------------------------
# Producción (etapa por defecto): sin dependencias de dev
# ---------------------------------------------------------------------------
FROM base AS prod

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project --no-dev

COPY --chown=app:app . /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

USER app

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/utils/health-check/')"]

CMD ["sh", "-c", "bash scripts/prestart.sh && exec fastapi run --host 0.0.0.0 --port 8000 --workers 4"]
