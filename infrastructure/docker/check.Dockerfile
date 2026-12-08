# Throwaway image for scripts/check_in_docker.sh: Python 3.12 + uv + Tesseract (for the OCR tests).
FROM python:3.12.12-slim-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.12.17
