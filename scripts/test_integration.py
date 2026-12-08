"""Run the integration tests against the PostgreSQL and Redis started by `docker compose up`.

Reads credentials from the repository's .env (written by scripts/init_env.py), points the tests
at a separate `<db>_test` database and Redis db 1, then runs pytest. Credentials are passed to
pytest through the environment only and are never printed.

Usage:
    uv run python scripts/test_integration.py            # integration tests only
    uv run python scripts/test_integration.py -k audit   # extra args go to pytest
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main(argv: list[str]) -> int:
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        print("No .env found. Run: uv run python scripts/init_env.py", file=sys.stderr)
        return 2
    values = read_env(env_file)
    user = values.get("POSTGRES_USER", "edaip")
    password = values.get("POSTGRES_PASSWORD", "")
    db = values.get("POSTGRES_DB", "edaip")
    host = os.environ.get("EDAIP_TEST_PG_HOST", "127.0.0.1")
    port = os.environ.get("EDAIP_TEST_PG_PORT", "5433")

    env = dict(os.environ)
    env.setdefault(
        "EDAIP_TEST_DATABASE_URL",
        f"postgresql+psycopg://{quote(user, safe='')}:{quote(password, safe='')}@{host}:{port}/{db}_test",
    )
    env.setdefault("EDAIP_TEST_REDIS_URL", os.environ.get("EDAIP_TEST_REDIS_URL", "redis://127.0.0.1:6380/1"))
    # MinIO for the Bronze store tests (a separate bucket, see tests/integration/conftest.py).
    env.setdefault("EDAIP_TEST_S3_ENDPOINT", "http://127.0.0.1:9000")
    if values.get("MINIO_ROOT_USER"):
        env.setdefault("EDAIP_TEST_S3_ACCESS_KEY", values["MINIO_ROOT_USER"])
        env.setdefault("EDAIP_TEST_S3_SECRET_KEY", values.get("MINIO_ROOT_PASSWORD", ""))
    if values.get("EDAIP_SECRET_KEY"):
        env.setdefault("EDAIP_SECRET_KEY", values["EDAIP_SECRET_KEY"])

    print(
        f"Integration tests against {host}:{port}/{db}_test and Redis db 1 (credentials from .env, not shown)"
    )
    cmd = [sys.executable, "-m", "pytest", "-m", "integration", *argv]
    return subprocess.call(cmd, cwd=REPO_ROOT, env=env)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
