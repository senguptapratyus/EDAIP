#!/bin/sh
# Run the backend checks inside a throwaway container, for machines where the host Python can't run
# (for example, Windows Application Control blocking .venv\Scripts\python.exe).
# The container gets its own venv (/opt/venv), so the host .venv is never touched. The image
# (infrastructure/docker/check.Dockerfile) adds uv and Tesseract for the OCR tests.
#
#   sh scripts/check_in_docker.sh unit                # ruff, format check, mypy, unit tests
#   sh scripts/check_in_docker.sh integration [args]  # integration tests against the compose services
#
# Needs `docker compose up -d` for `integration`. Extra args go to pytest.
set -e
MODE="${1:-unit}"
[ $# -gt 0 ] && shift
ROOT="$(cd "$(dirname "$0")/.." && { pwd -W 2>/dev/null || pwd; })"  # pwd -W gives D:/... in Git Bash

INNER='set -e
cd /src
export UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy
uv sync --frozen --all-packages -q
if [ "$MODE" = unit ]; then
  uv run --frozen ruff check .
  uv run --frozen ruff format --check .
  uv run --frozen mypy backend/app scripts packages/ingestion/edaip_ingestion packages/ocr/edaip_ocr
  uv run --frozen pytest -m "not integration" -q -p no:cacheprovider "$@"
else
  EDAIP_TEST_PG_HOST=postgres EDAIP_TEST_PG_PORT=5432 EDAIP_TEST_REDIS_URL=redis://redis:6379/1 \
    EDAIP_TEST_S3_ENDPOINT=http://minio:9000 \
    uv run --frozen python scripts/test_integration.py -q -p no:cacheprovider "$@"
fi'

# Rebuilt only when the Dockerfile changes (layer cache).
docker build -q -t edaip-check:dev -f "$ROOT/infrastructure/docker/check.Dockerfile" "$ROOT/infrastructure/docker" >/dev/null

NET=""
[ "$MODE" = integration ] && NET="--network edaip_default"
# MSYS_NO_PATHCONV stops Git Bash rewriting the container paths.
MSYS_NO_PATHCONV=1 docker run --rm $NET -e MODE="$MODE" \
  -v "$ROOT:/src" -v edaip-uvcache:/root/.cache/uv \
  edaip-check:dev sh -c "$INNER" sh "$@"
