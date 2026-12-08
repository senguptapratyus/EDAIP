"""Job functions. Each must be importable by the worker process and take only plain arguments."""

from __future__ import annotations

from datetime import UTC, datetime


def ping() -> str:
    """Round-trip check used by tests to prove a worker is consuming the queue."""
    return f"pong {datetime.now(UTC).isoformat()}"
