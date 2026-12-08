"""Clearly labelled demo review items (fake data only) so the Review Center can be tried before
the real pipeline stages exist. Only available when EDAIP_ENV=dev."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config_files import PlatformConfig
from app.models.review import ReviewItem
from app.services import review

DEMO_ACTOR = "demo-seed"


def seed(session: Session, config: PlatformConfig) -> list[ReviewItem]:
    t = config.thresholds
    proposals = [
        (
            review.Proposal(
                gate="G1",
                stage="discover",
                kind="source.accept",
                proposed_by=DEMO_ACTOR,
                title="[Demo] Accept source: City air-quality open data (CSV)",
                summary="Licence recorded as CC BY 4.0. robots.txt allows /data/. No personal data detected.",
                payload={
                    "url": "https://example.org/open-data/air-quality.csv",
                    "licence": "CC BY 4.0",
                    "robots_allowed": True,
                    "pii_flag": False,
                },
                confidence=0.97,
            ),
            None,
        ),
        (
            review.Proposal(
                gate="G5",
                stage="cleaning",
                kind="cleaning.transform",
                proposed_by=DEMO_ACTOR,
                title="[Demo] Standardise dates in column 'signup_date' to YYYY-MM-DD",
                summary=(
                    "Default rule 13 would change 3 values. 1 value could not be parsed and stays unchanged."
                ),
                payload={"column": "signup_date", "rule": "Standardise dates"},
                affected_rows=[
                    {"row": 2, "column": "signup_date", "before": "05/02/2024", "after": "2024-02-05"},
                    {"row": 5, "column": "signup_date", "before": "15.03.2024", "after": "2024-03-15"},
                    {"row": 9, "column": "signup_date", "before": "2024/4/1", "after": "2024-04-01"},
                ],
            ),
            None,
        ),
        (
            review.Proposal(
                gate="G5",
                stage="cleaning",
                kind="cleaning.drop_rows",
                proposed_by=DEMO_ACTOR,
                risk="high",
                title="[Demo] Remove 2 duplicate customer rows (keep first)",
                summary=(
                    "Rows identical in every column. Removing rows is high-risk and needs a typed reason."
                ),
                payload={"dedup_method": "keep-first"},
                affected_rows=[
                    {"row": 4, "id": "004", "name": "Dave Brown", "email": "dave@example.com"},
                    {"row": 11, "id": "011", "name": "Fay Green", "email": "fay@example.com"},
                ],
            ),
            None,
        ),
        (
            review.Proposal(
                gate="G6",
                stage="mapping",
                kind="mapping.column",
                proposed_by=DEMO_ACTOR,
                title="[Demo] Map SRC_CUSTOMER.CUST_EMAIL → customer.email_address",
                summary="Confidence 0.83, margin 0.41 over the runner-up (model client-v3).",
                payload={
                    "source": "SRC_CUSTOMER.CUST_EMAIL",
                    "target": "customer.email_address",
                    "margin": 0.41,
                    "model_version": "client-v3",
                    "model_kind": "client",
                    "contributions": {
                        "value_containment": 2.1,
                        "semantic_type_match": 1.6,
                        "name_containment": 0.9,
                    },
                },
                confidence=0.83,
            ),
            t.mapping.auto_approve,
        ),
        (
            review.Proposal(
                gate="G6",
                stage="mapping",
                kind="mapping.column",
                proposed_by=DEMO_ACTOR,
                title="[Demo] Map SRC_CUSTOMER.CUST_ID → customer.customer_id",
                summary="Confidence 0.93, margin 0.62 over the runner-up (model client-v3).",
                payload={
                    "source": "SRC_CUSTOMER.CUST_ID",
                    "target": "customer.customer_id",
                    "margin": 0.62,
                    "model_version": "client-v3",
                    "model_kind": "client",
                    "contributions": {
                        "cardinality_ratio": 3.4,
                        "value_containment": 2.8,
                        "name_containment": 1.1,
                    },
                },
                confidence=0.93,
            ),
            t.mapping.auto_approve,
        ),
        (
            review.Proposal(
                gate="G3",
                stage="ocr",
                kind="ocr.field",
                proposed_by=DEMO_ACTOR,
                title="[Demo] Check OCR value for 'Invoice total' on page 2",
                summary="Read as '1,2O4.50' with confidence 0.62 (letter O where a zero is expected).",
                payload={
                    "document": "invoice_0001.pdf",
                    "page": 2,
                    "field": "Invoice total",
                    "read": "1,2O4.50",
                    "suggested": "1,204.50",
                },
                confidence=0.62,
            ),
            t.ocr.auto_approve,
        ),
        (
            review.Proposal(
                gate="G7",
                stage="warehouse",
                kind="warehouse.load",
                proposed_by=DEMO_ACTOR,
                risk="high",
                title="[Demo] Load gold.customer (1,240 rows) into PostgreSQL 'analytics'",
                summary="Connection test passed. Target table will be replaced.",
                payload={"target": "analytics.public.customer", "rows": 1240, "mode": "replace"},
                affected_row_count=1240,
            ),
            None,
        ),
    ]
    items = []
    for proposal, threshold in proposals:
        rule = None
        if threshold is not None:
            rule = "mapping.auto_approve" if proposal.gate == "G6" else "ocr.auto_approve"
        items.append(
            review.create(session, proposal, config, auto_approve_threshold=threshold, auto_rule=rule)
        )
    return items
