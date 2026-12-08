"""Append-only, hash-chained audit log.

Every state change in the platform calls `append`. Details are redacted before hashing and
storage, so credentials can never reach the log even if a caller passes them by mistake.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.redaction import redact
from app.models.audit import AuditEvent

GENESIS_HASH = "0" * 64
# Arbitrary constant: serialises appends so two concurrent writers cannot fork the chain.
_ADVISORY_LOCK_KEY = 0x45444149  # "EDAI"


def _canonical_time(ts: datetime) -> str:
    return ts.astimezone(UTC).isoformat(timespec="microseconds")


def compute_hash(
    *,
    prev_hash: str,
    occurred_at: datetime,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str | None,
    details: dict[str, Any],
) -> str:
    body = json.dumps(
        {
            "prev_hash": prev_hash,
            "occurred_at": _canonical_time(occurred_at),
            "actor": actor,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "details": details,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def append(
    session: Session,
    *,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    """Add an audit event to the caller's transaction. The caller commits."""
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _ADVISORY_LOCK_KEY})
    prev = session.execute(select(AuditEvent.hash).order_by(AuditEvent.id.desc()).limit(1)).scalar()
    clean = json.loads(json.dumps(redact(details or {}), default=str))
    occurred_at = datetime.now(UTC)
    prev_hash = prev or GENESIS_HASH
    event = AuditEvent(
        occurred_at=occurred_at,
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=clean,
        prev_hash=prev_hash,
        hash=compute_hash(
            prev_hash=prev_hash,
            occurred_at=occurred_at,
            actor=actor,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=clean,
        ),
    )
    session.add(event)
    session.flush()
    return event


@dataclass(frozen=True)
class ChainCheck:
    ok: bool
    checked: int
    first_bad_id: int | None
    problem: str | None


def verify_chain(session: Session, batch: int = 1000) -> ChainCheck:
    """Recompute every hash in id order and confirm each row links to the one before it."""
    expected_prev = GENESIS_HASH
    checked = 0
    last_id = 0
    while True:
        rows = session.scalars(
            select(AuditEvent).where(AuditEvent.id > last_id).order_by(AuditEvent.id).limit(batch)
        ).all()
        if not rows:
            return ChainCheck(True, checked, None, None)
        for ev in rows:
            if ev.prev_hash != expected_prev:
                return ChainCheck(False, checked, ev.id, "link to previous event is broken")
            recomputed = compute_hash(
                prev_hash=ev.prev_hash,
                occurred_at=ev.occurred_at,
                actor=ev.actor,
                action=ev.action,
                entity_type=ev.entity_type,
                entity_id=ev.entity_id,
                details=ev.details,
            )
            if recomputed != ev.hash:
                return ChainCheck(False, checked, ev.id, "stored content does not match its hash")
            expected_prev = ev.hash
            checked += 1
            last_id = ev.id
