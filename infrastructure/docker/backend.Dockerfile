# Backend API + worker image. Build context: repository root.
FROM python:3.12.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

# Tesseract: the OCR engine that is always available (PaddleOCR is an opt-in extra).
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv==0.12.17 \
    && useradd --create-home --uid 10001 app

WORKDIR /app

# 1) dependencies only (cached until the lockfile changes)
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/pyproject.toml
COPY packages/data_quality/pyproject.toml packages/data_quality/pyproject.toml
COPY packages/mapping/pyproject.toml packages/mapping/pyproject.toml
COPY packages/synthetic/pyproject.toml packages/synthetic/pyproject.toml
COPY packages/ingestion/pyproject.toml packages/ingestion/pyproject.toml
COPY packages/ocr/pyproject.toml packages/ocr/pyproject.toml
RUN uv sync --frozen --all-packages --no-dev --no-install-workspace

# 2) source
COPY packages packages
COPY backend backend
COPY configs configs
RUN uv sync --frozen --all-packages --no-dev && chown -R app:app /app

USER app
WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.core.control_db && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
