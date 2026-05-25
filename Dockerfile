# =============================================================================
# Stage 1: Base image with system dependencies
# =============================================================================
FROM python:3.12-slim-bookworm AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1 \
    PYTHONPATH="/app/src"

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install poetry

RUN groupadd --gid 1000 appuser && \
    useradd --uid 1000 --gid appuser --shell /bin/bash --create-home appuser

# =============================================================================
# Stage 2: Dependencies installation
# =============================================================================
FROM base AS deps

WORKDIR /app

COPY pyproject.toml README.md ./

RUN poetry config virtualenvs.create true && \
    poetry config virtualenvs.in-project true && \
    poetry env use python3.12 && \
    poetry install --no-root --only main --no-interaction --no-ansi

# =============================================================================
# Stage 3: Production image
# =============================================================================
FROM deps AS production

WORKDIR /app

COPY --chown=appuser:appuser src/ ./src/
COPY --chown=appuser:appuser alembic.ini ./

RUN mkdir -p /app/logs && chown -R appuser:appuser /app

USER appuser

CMD ["poetry", "run", "python", "-m", "kufar_notifier_bot.main"]
