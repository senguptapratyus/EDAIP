"""Schemas inside a client database (docs/DQ_IMAP_PLAN.md section 4.3).

``governance`` is created at provisioning (decision D3): review queue, audit log (append-only),
datasets, the catalog and the run registry. Every other schema belongs to one phase and is created
on first use by :func:`ensure_schema`. Every DDL statement is idempotent, so running a pipeline
twice creates nothing new. Every table carries ``run_id``.
"""

from __future__ import annotations

from sqlalchemy import Connection, text

from app.models import Base
from app.models.ddl import append_only_sql, append_only_table_sql, quote_ident

GOVERNANCE = "governance"

_GOVERNANCE_EXTRA = """
CREATE TABLE IF NOT EXISTS governance.run (
    run_id uuid PRIMARY KEY,
    client_id uuid NOT NULL,
    source_name text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS governance.catalog (
    schema_name text NOT NULL,
    table_name text NOT NULL,
    source_name text,
    layer text NOT NULL,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    columns jsonb NOT NULL DEFAULT '[]',
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (schema_name, table_name)
);
"""

# Fixed tables per phase. Data tables (raw_<source>, <source>_v<n>, <entity>) are added by the
# phase itself and registered in governance.catalog.
PHASE_DDL: dict[str, str] = {
    "ingestion": """
CREATE TABLE IF NOT EXISTS ingestion.runs (
    run_id uuid PRIMARY KEY REFERENCES governance.run(run_id),
    source_name text NOT NULL,
    tables jsonb NOT NULL DEFAULT '[]',
    created_at timestamptz NOT NULL DEFAULT now()
);
""",
    "quality": """
CREATE TABLE IF NOT EXISTS quality.assessments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    table_name text NOT NULL,
    report jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS quality.scores (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    table_name text NOT NULL,
    overall double precision,
    dimensions jsonb NOT NULL,
    weights jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS quality.rule_candidates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    table_name text NOT NULL,
    candidate_key text NOT NULL,
    review_item_id uuid,
    payload jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS quality.rules (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    table_name text NOT NULL,
    column_name text NOT NULL,
    kind text NOT NULL,
    params jsonb NOT NULL,
    origin text NOT NULL,
    approved_by text NOT NULL,
    review_item_id uuid
);
""",
    "cleaning": """
CREATE TABLE IF NOT EXISTS cleaning.runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    source_table text NOT NULL,
    version integer NOT NULL,
    table_name text NOT NULL,
    approved_items jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_table, version)
);
CREATE TABLE IF NOT EXISTS cleaning.changes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    table_name text NOT NULL,
    review_item_id uuid NOT NULL,
    change jsonb NOT NULL
);
""",
    "mapping": """
CREATE TABLE IF NOT EXISTS mapping.model_versions (
    model_version_id text PRIMARY KEY,
    parent_version_id text,
    kind text NOT NULL,
    feature_set jsonb NOT NULL,
    coefficients jsonb NOT NULL,
    intercept double precision NOT NULL,
    training_snapshot jsonb NOT NULL,
    metrics jsonb NOT NULL,
    status text NOT NULL CHECK (status in ('active', 'candidate', 'retired')),
    run_id uuid REFERENCES governance.run(run_id),
    trained_at timestamptz NOT NULL DEFAULT now(),
    promoted_at timestamptz
);
CREATE TABLE IF NOT EXISTS mapping.proposals (
    proposal_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    source_table text NOT NULL,
    source_column text NOT NULL,
    target_table text NOT NULL,
    target_column text NOT NULL,
    features jsonb NOT NULL,
    confidence double precision NOT NULL CHECK (confidence >= 0 AND confidence < 1),
    margin double precision NOT NULL,
    model_version_id text NOT NULL,
    review_item_id uuid,
    routed_to text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS mapping.candidates (
    proposal_id uuid NOT NULL REFERENCES mapping.proposals(proposal_id),
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    target_table text NOT NULL,
    target_column text NOT NULL,
    features jsonb NOT NULL,
    confidence double precision NOT NULL CHECK (confidence >= 0 AND confidence < 1),
    PRIMARY KEY (proposal_id, target_table, target_column)
);
CREATE TABLE IF NOT EXISTS mapping.feedback (
    feedback_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    proposal_id uuid NOT NULL REFERENCES mapping.proposals(proposal_id),
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    decision text NOT NULL CHECK (decision in ('approve', 'reject', 'modify', 'implied')),
    source_table text NOT NULL,
    source_column text NOT NULL,
    target_table text NOT NULL,
    target_column text NOT NULL,
    label smallint NOT NULL CHECK (label in (0, 1)),
    features jsonb NOT NULL,
    model_version_id text NOT NULL,
    reviewer text NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT now()
);
""",
    "warehouse": """
CREATE TABLE IF NOT EXISTS warehouse.loads (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    entity text NOT NULL,
    rows integer NOT NULL,
    review_item_id uuid NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
""",
    "reporting": """
CREATE TABLE IF NOT EXISTS reporting.stored_queries (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    name text NOT NULL,
    sql text NOT NULL
);
CREATE TABLE IF NOT EXISTS reporting.results (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES governance.run(run_id),
    query_id bigint NOT NULL REFERENCES reporting.stored_queries(id),
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
""",
}

# Tables that must never change once written.
APPEND_ONLY = {"mapping": ("feedback",)}


def _run(conn: Connection, sql: str) -> None:
    for statement in sql.split(";"):
        if statement.strip():
            conn.execute(text(statement))


def create_governance(conn: Connection) -> None:
    """Idempotent. ``conn`` has search_path = governance, so the shared ORM tables land there."""
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {quote_ident(GOVERNANCE)}"))
    conn.execute(text(f"SET LOCAL search_path TO {quote_ident(GOVERNANCE)}"))
    Base.metadata.create_all(conn, checkfirst=True)
    for statement in append_only_sql(GOVERNANCE):
        conn.execute(text(statement))
    _run(conn, _GOVERNANCE_EXTRA)


def create_phase(conn: Connection, phase: str) -> None:
    if phase not in PHASE_DDL:
        raise ValueError(f"unknown phase {phase!r}")
    conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {quote_ident(phase)}"))
    _run(conn, PHASE_DDL[phase])
    for table in APPEND_ONLY.get(phase, ()):
        for statement in append_only_table_sql(phase, table):
            conn.execute(text(statement))


def existing_schemas(conn: Connection) -> set[str]:
    rows = conn.execute(
        text(
            "SELECT schema_name FROM information_schema.schemata "
            "WHERE schema_name NOT LIKE 'pg_%' AND schema_name NOT IN ('information_schema', 'public')"
        )
    )
    return {r[0] for r in rows}
