"""Job functions. Each must be importable by the worker process and take only plain arguments.

Arguments are ids only: no file contents and no credentials pass through Redis. Jobs that touch the
database open their own session and commit once at the end.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime


def ping() -> str:
    """Round-trip check used by tests to prove a worker is consuming the queue."""
    return f"pong {datetime.now(UTC).isoformat()}"


def collect_source_job(source_id: str, actor: str) -> str:
    """Stage 2 collection for one approved source. Returns the ingestion run id."""
    from app.core.config_files import get_config
    from app.core.db import get_sessionmaker
    from app.models import ReviewItem
    from app.repositories.bronze_store import BronzeStore
    from app.services import appliers, ingestion

    with get_sessionmaker()() as session:
        run = ingestion.collect_source(session, BronzeStore(), uuid.UUID(source_id), actor, get_config())
        g2 = session.get(ReviewItem, run.review_item_id) if run.review_item_id else None
        followups = (
            appliers.ocr_followups(session, run.id, actor) if g2 and g2.status == "auto_approved" else []
        )
        session.commit()
    appliers.enqueue(followups)  # G2 passed by rule: read the scans now
    return str(run.id)


def ocr_job(object_id: str, actor: str) -> str:
    """Stage 3 for one landed image or PDF. Returns the OCR document id."""
    from app.core.config_files import get_config
    from app.core.db import get_sessionmaker
    from app.repositories.bronze_store import BronzeStore
    from app.services import ocr

    with get_sessionmaker()() as session:
        doc = ocr.run_ocr(session, BronzeStore(), uuid.UUID(object_id), actor, get_config())
        session.commit()
        return str(doc.id)
