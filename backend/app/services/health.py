"""Dependency checks for /health. Each check is short-timeout and never raises."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from sqlalchemy import text

from app.core.db import get_engine
from app.core.redaction import redact_text
from app.core.settings import get_settings
from app.repositories.object_store import get_s3_client
from app.workers.queue import get_redis


def _timed(check: Callable[[], str | None]) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        detail = check()
        return {
            "status": "ok",
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
            "detail": detail,
        }
    except Exception as exc:  # report any failure as data, never crash the health endpoint
        message = redact_text(f"{type(exc).__name__}: {exc}")[:300]
        return {
            "status": "error",
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
            "detail": message,
        }


def _database() -> str:
    with get_engine().connect() as conn:
        version = conn.execute(text("SHOW server_version")).scalar()
    return f"PostgreSQL {version}"


def _object_store() -> str:
    client = get_s3_client()
    names = {b["Name"] for b in client.list_buckets().get("Buckets", [])}
    missing = [b for b in get_settings().buckets if b not in names]
    if missing:
        raise RuntimeError(f"missing buckets: {', '.join(missing)}")
    return f"{len(names)} buckets"


def _queue() -> str:
    redis = get_redis()
    redis.ping()
    workers = redis.scard("rq:workers")
    return f"{workers} worker(s) connected"


def check_all() -> dict[str, Any]:
    components = {
        "database": _timed(_database),
        "object_store": _timed(_object_store),
        "queue": _timed(_queue),
    }
    overall = "ok" if all(c["status"] == "ok" for c in components.values()) else "degraded"
    return {"status": overall, "components": components}
