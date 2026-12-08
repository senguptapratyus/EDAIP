"""Job functions. Each must be importable by the worker process and take only plain arguments."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config_store import ConfigStore


def ping() -> str:
    """Round-trip check used by tests to prove a worker is consuming the queue."""
    return f"pong {datetime.now(UTC).isoformat()}"


def retrain_for(control: Session, client_id: uuid.UUID, *, force: bool = False) -> dict[str, Any]:
    """Retrain one client's mapping model from its reviewer decisions.

    ``learning.retrain`` decides whether there is enough new feedback
    (``mapping.retrain.min_new_feedback``, per client) and whether the candidate is promoted; a
    model that is not better than the active one is stored as a candidate and never used.
    """
    from app.tenancy import learning
    from app.tenancy.service import handle

    h = handle(control, client_id)
    try:
        r = learning.retrain(h, ConfigStore(control).lookup(client_id), force=force)
    finally:
        h.engine.dispose()
    return {
        "client_id": str(client_id),
        "trained": r.trained,
        "reason": r.reason,
        "version": r.version,
        "promoted": r.promoted,
    }


def retrain_mapping(client_id: str, force: bool = False) -> dict[str, Any]:
    """RQ entry point for one client (enqueued after reviews or by the nightly schedule)."""
    from app.core.control_db import get_control_sessionmaker

    with get_control_sessionmaker()() as control:
        return retrain_for(control, uuid.UUID(client_id), force=force)


def retrain_all_due() -> list[dict[str, Any]]:
    """The scheduled run (``mapping.retrain.schedule``): every ready client, each judged by its own
    feedback count. One client failing does not stop the others; the failure is reported."""
    from app.core.control_db import get_control_sessionmaker
    from app.models.control import Tenant

    out: list[dict[str, Any]] = []
    with get_control_sessionmaker()() as control:
        ids = control.scalars(select(Tenant.client_id).where(Tenant.status == "ready")).all()
        for cid in ids:
            try:
                out.append(retrain_for(control, cid))
            except Exception as exc:  # reported, not swallowed: the result lists it
                out.append(
                    {"client_id": str(cid), "trained": False, "reason": f"error: {type(exc).__name__}"}
                )
    return out
