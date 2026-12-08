"""What happens after a person (or rule) decides a review item, for stages 1-3.

`apply(session, item, actor)` carries the decision through to the stage's records inside the same
transaction and returns the follow-up jobs to queue. The caller queues them only after the commit,
so a job never sees an uncommitted decision:
- G1 approved: collect each approved source.
- G2 approved: OCR each landed image or scanned PDF that wasn't dropped.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BronzeObject, IngestionRun, IngestionRunObject, ReviewItem, Source, TopicRequest
from app.services import ocr, topics

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class FollowUp:
    func: str  # dotted path of a job in app.workers.jobs
    args: tuple[str, ...]


def ocr_followups(session: Session, run_id: uuid.UUID, actor: str) -> list[FollowUp]:
    ids = session.scalars(
        select(BronzeObject.id)
        .join(IngestionRunObject, IngestionRunObject.bronze_object_id == BronzeObject.id)
        .where(
            IngestionRunObject.run_id == run_id,
            BronzeObject.needs_ocr.is_(True),
            BronzeObject.excluded.is_(False),
        )
    ).all()
    return [FollowUp("app.workers.jobs.ocr_job", (str(i), actor)) for i in ids]


def apply(session: Session, item: ReviewItem, actor: str) -> list[FollowUp]:
    if item.status not in ("approved", "rejected"):
        return []
    if item.gate == "G1":
        topics.apply_g1_decision(session, item, actor)
        if item.status == "approved":
            topic = session.scalar(select(TopicRequest).where(TopicRequest.review_item_id == item.id))
            if topic is not None:
                srcs = session.scalars(
                    select(Source.id).where(
                        Source.topic_request_id == topic.id, Source.approval_status == "approved"
                    )
                ).all()
                return [FollowUp("app.workers.jobs.collect_source_job", (str(s), actor)) for s in srcs]
    elif item.gate == "G2" and item.status == "approved":
        run = session.scalar(select(IngestionRun).where(IngestionRun.review_item_id == item.id))
        if run is not None:
            return ocr_followups(session, run.id, actor)
    elif item.gate == "G3":
        ocr.apply_g3_decision(session, item, actor)
    return []


def enqueue(followups: list[FollowUp], queue: Any = None) -> list[str]:
    """Queue follow-up jobs. A queue outage is logged, not raised: the decision is already saved,
    and the work can be started again from the stage page."""
    if not followups:
        return []
    try:
        if queue is None:
            from app.workers.queue import get_queue

            queue = get_queue()
        return [queue.enqueue(f.func, *f.args, job_timeout=1800).id for f in followups]
    except Exception as exc:
        log.warning("could not queue %d follow-up job(s): %s", len(followups), type(exc).__name__)
        return []
