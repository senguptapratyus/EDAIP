"""The pipeline phases on a client's database, each in its own schema created on first use.

ingestion (Bronze, immutable) -> quality (assessments, scores, G4 inferred rules) -> cleaning
(Silver, a new table per approved run) -> mapping (proposals at G6, feedback, model versions) ->
warehouse (Gold, approved loads only) -> reporting (stored queries over Gold).

Every row written carries the run_id from ``ingestion``; every proposal goes to the client's
governance review queue; nothing is applied without ``review.require_approved``.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from typing import Any

import pandas as pd
from sqlalchemy import text

import edaip_dq
from app.core.config_files import PlatformConfig, load_config
from app.core.config_store import Lookup
from app.core.settings import get_settings
from app.models.ddl import append_only_table_sql, quote_ident
from app.services import dq, mapping, review
from app.tenancy.service import TenantHandle, ensure_schema, register_table
from edaip_mapping.model import LogisticModel
from edaip_mapping.signals import FEATURES


def _ident(name: str) -> str:
    """Lower snake identifier for a generated table/column name (then strictly validated)."""
    out = "".join(ch.lower() if ch.isalnum() else "_" for ch in str(name)).strip("_")
    if not out or not out[0].isalpha():
        out = f"t_{out}"
    quote_ident(out[:63])
    return out[:63]


def platform_config(get: Lookup) -> PlatformConfig:
    return load_config(get_settings().config_dir, get)


def _create_text_table(conn: Any, schema: str, table: str, columns: list[str]) -> list[str]:
    cols = [_ident(c) for c in columns]
    if len(set(cols)) != len(cols):
        raise ValueError(f"column names collide after normalising: {columns}")
    body = ", ".join(f"{quote_ident(c)} text" for c in cols)
    conn.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS {quote_ident(schema)}.{quote_ident(table)} "
            f"(run_id uuid NOT NULL REFERENCES governance.run(run_id), row_no integer NOT NULL, {body})"
        )
    )
    return cols


def _insert_frame(
    conn: Any, schema: str, table: str, cols: list[str], df: pd.DataFrame, run_id: uuid.UUID
) -> None:
    if df.empty:
        return
    names = ", ".join(["run_id", "row_no", *(quote_ident(c) for c in cols)])
    params = ", ".join([":run_id", ":row_no", *(f":c{i}" for i in range(len(cols)))])
    # Identifiers are generated and pass quote_ident's strict check; values are bound parameters.
    sql = text(f"INSERT INTO {quote_ident(schema)}.{quote_ident(table)} ({names}) VALUES ({params})")  # noqa: S608
    rows = []
    for i, rec in enumerate(df.itertuples(index=False)):
        row: dict[str, Any] = {"run_id": run_id, "row_no": i}
        for j, v in enumerate(rec):
            row[f"c{j}"] = None if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)
        rows.append(row)
    conn.execute(sql, rows)


def _read(h: TenantHandle, schema: str, table: str, run_id: uuid.UUID) -> pd.DataFrame:
    with h.engine.connect() as conn:
        res = conn.execute(
            text(
                f"SELECT * FROM {quote_ident(schema)}.{quote_ident(table)} WHERE run_id = :r ORDER BY row_no"  # noqa: S608
            ),
            {"r": run_id},
        )
        df = pd.DataFrame(res.fetchall(), columns=list(res.keys()))
    return (
        df.drop(columns=["run_id", "row_no"])
        .astype("str")
        .where(df.drop(columns=["run_id", "row_no"]).notna(), None)
    )


# ----------------------------------------------------------------------------- ingestion (Bronze)


def _bronze_name(conn: Any, source: str, columns: list[str]) -> str:
    """raw_<source>; if that table exists with other columns (the source changed shape), a new table
    raw_<source>_<hash of columns> is used instead. Bronze tables are never altered."""
    base = _ident(f"raw_{source}")[:50]
    wanted = ["run_id", "row_no", *(_ident(c) for c in columns)]
    for name in (base, f"{base}_{hashlib.sha256('|'.join(wanted).encode()).hexdigest()[:8]}"):
        have = [
            r[0]
            for r in conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema = 'ingestion' "
                    "AND table_name = :t ORDER BY ordinal_position"
                ),
                {"t": name},
            )
        ]
        if not have or have == wanted:
            return name
    raise ValueError(f"cannot find a Bronze table name for {source}")


def ingest(
    control: Any, h: TenantHandle, run_id: uuid.UUID, source_name: str, tables: Mapping[str, pd.DataFrame]
) -> list[str]:
    ensure_schema(control, h, "ingestion", run_id)
    written = []
    with h.engine.begin() as conn:
        for name, df in tables.items():
            table = _bronze_name(conn, name, [str(c) for c in df.columns])
            cols = _create_text_table(conn, "ingestion", table, [str(c) for c in df.columns])
            for statement in append_only_table_sql("ingestion", table):
                conn.execute(text(statement))
            _insert_frame(conn, "ingestion", table, cols, df, run_id)
            register_table(
                conn,
                schema="ingestion",
                table=table,
                layer="bronze",
                run_id=run_id,
                columns=cols,
                source_name=name,
            )
            written.append(table)
        conn.execute(
            text(
                "INSERT INTO ingestion.runs (run_id, source_name, tables) VALUES (:r, :s, CAST(:t AS jsonb))"
            ),
            {"r": run_id, "s": source_name, "t": json.dumps(written)},
        )
    return written


def raw(h: TenantHandle, run_id: uuid.UUID, table: str) -> pd.DataFrame:
    return _read(h, "ingestion", table, run_id)


# ----------------------------------------------------------------------------- quality


def assess(
    control: Any, h: TenantHandle, run_id: uuid.UUID, tables: list[str], get: Lookup
) -> dict[str, dict]:
    """Assess each Bronze table, store the report and score, and queue inferred rules at G4."""
    ensure_schema(control, h, "quality", run_id)
    settings = edaip_dq.DQSettings.from_lookup(get)
    config = platform_config(get)
    out: dict[str, dict] = {}
    with h.session() as s, s.begin():
        rejected = dq.rejected_rule_keys(s)
        for table in tables:
            df = raw(h, run_id, table)
            report = dq.assess(df, settings=settings)
            score = report["quality_score"]
            s.execute(
                text(
                    "INSERT INTO quality.assessments (run_id, table_name, report) "
                    "VALUES (:r, :t, CAST(:j AS jsonb))"
                ),
                {"r": run_id, "t": table, "j": json.dumps(report, default=str)},
            )
            s.execute(
                text(
                    "INSERT INTO quality.scores (run_id, table_name, overall, dimensions, weights) "
                    "VALUES (:r, :t, :o, CAST(:d AS jsonb), CAST(:w AS jsonb))"
                ),
                {
                    "r": run_id,
                    "t": table,
                    "o": score["overall"],
                    "d": json.dumps(score["dimensions"]),
                    "w": json.dumps(
                        {"severity": score["severity_weights"], "dimension": score["dimension_weights"]}
                    ),
                },
            )
            candidates = dq.infer_rules(df, report, settings=settings)
            for p in dq.rule_proposals(candidates, rejected_keys=rejected):
                p.run_id = run_id
                p.payload = {**p.payload, "table": table}
                item = review.create(s, p, config)
                s.execute(
                    text(
                        "INSERT INTO quality.rule_candidates "
                        "(run_id, table_name, candidate_key, review_item_id, payload) "
                        "VALUES (:r, :t, :k, :i, CAST(:p AS jsonb))"
                    ),
                    {
                        "r": run_id,
                        "t": table,
                        "k": p.payload["key"],
                        "i": item.id,
                        "p": json.dumps(p.payload, default=str),
                    },
                )
            out[table] = report
    return out


# ----------------------------------------------------------------------------- cleaning (Silver)


def propose_cleaning(h: TenantHandle, run_id: uuid.UUID, table: str, get: Lookup) -> list:
    settings = edaip_dq.DQSettings.from_lookup(get)
    config = platform_config(get)
    proposal = dq.propose_cleaning(raw(h, run_id, table), settings=settings)
    with h.session() as s, s.begin():
        props = dq.review_proposals(proposal)
        for p in props:
            p.run_id = run_id
            p.payload = {**p.payload, "table": table}
        items = dq.queue_cleaning(s, props, config, get)
        return [i.id for i in items]


def apply_cleaning(
    control: Any, h: TenantHandle, run_id: uuid.UUID, table: str, item_ids: list[uuid.UUID], get: Lookup
) -> str | None:
    """Apply the APPROVED cleaning items to a new Silver version. Nothing approved -> nothing written
    (and the cleaning schema is not created: it appears with the first approved run)."""
    with h.session() as s:
        found = [s.get(review.ReviewItem, i) for i in item_ids]
        approved = [i.id for i in found if i is not None and i.status in review.APPROVED_STATUSES]
        items = [review.require_approved(s, i) for i in approved]
    if not items:
        return None
    settings = edaip_dq.DQSettings.from_lookup(get)
    df = raw(h, run_id, table)
    proposal = dq.propose_cleaning(df, settings=settings)
    cells = {(i.payload["column"], i.payload["rule"]) for i in items if i.kind == dq.CELL_KIND}
    drops = {i.payload["reason"] for i in items if i.kind == "cleaning.row_drops"}
    cleaned = df.copy()
    changes = proposal.changes
    applied = (
        changes[[(c, r) in cells for c, r in zip(changes.column, changes.rule, strict=True)]]
        if len(changes)
        else changes
    )
    for rec in applied.itertuples(index=False):
        cleaned.at[int(rec.source_row), rec.column] = rec.proposed_value
    if drops and len(proposal.dropped):
        rows = proposal.dropped[proposal.dropped.reason.isin(drops)].source_row.astype(int)
        cleaned = cleaned.drop(index=rows)
    ensure_schema(control, h, "cleaning", run_id)
    with h.engine.begin() as conn:
        version = conn.execute(
            text("SELECT coalesce(max(version), 0) + 1 FROM cleaning.runs WHERE source_table = :t"),
            {"t": table},
        ).scalar_one()
        name = _ident(f"{table.removeprefix('raw_')}_v{version}")
        cols = _create_text_table(conn, "cleaning", name, list(cleaned.columns))
        _insert_frame(conn, "cleaning", name, cols, cleaned.reset_index(drop=True), run_id)
        register_table(
            conn,
            schema="cleaning",
            table=name,
            layer="silver",
            run_id=run_id,
            columns=cols,
            source_name=table,
        )
        conn.execute(
            text(
                "INSERT INTO cleaning.runs (run_id, source_table, version, table_name, approved_items) "
                "VALUES (:r, :s, :v, :t, CAST(:i AS jsonb))"
            ),
            {"r": run_id, "s": table, "v": version, "t": name, "i": json.dumps([str(i.id) for i in items])},
        )
        for i in items:
            conn.execute(
                text(
                    "INSERT INTO cleaning.changes (run_id, table_name, review_item_id, change) "
                    "VALUES (:r, :t, :i, CAST(:c AS jsonb))"
                ),
                {
                    "r": run_id,
                    "t": name,
                    "i": i.id,
                    "c": json.dumps({"kind": i.kind, **i.payload}, default=str),
                },
            )
    return name


def silver(h: TenantHandle, run_id: uuid.UUID, name: str) -> pd.DataFrame:
    return _read(h, "cleaning", name, run_id)


# ----------------------------------------------------------------------------- mapping


def _require_ingested(h: TenantHandle, run_id: uuid.UUID) -> None:
    """Lineage: every phase row must trace to an ingestion run, so a run must ingest first."""
    with h.engine.connect() as conn:
        exists = conn.execute(text("SELECT to_regclass('ingestion.runs') IS NOT NULL")).scalar_one() and (
            conn.execute(text("SELECT 1 FROM ingestion.runs WHERE run_id = :r"), {"r": run_id}).first()
            is not None
        )
    if not exists:
        raise ValueError(f"run {run_id} has no ingestion record; ingest before proposing mappings")


def propose_mappings(
    control: Any,
    h: TenantHandle,
    run_id: uuid.UUID,
    source: Mapping[str, pd.DataFrame],
    target: Mapping[str, pd.DataFrame],
    get: Lookup,
    *,
    model: LogisticModel | None = None,
    model_evaluated: bool = False,
) -> list[dict[str, Any]]:
    """Score, queue at G6 and record every proposal in mapping.proposals with its model version."""
    _require_ingested(h, run_id)
    ensure_schema(control, h, "mapping", run_id)
    config = platform_config(get)
    props, scored = mapping.propose_scored(source, target, get, model=model, run_id=run_id)
    by_source = {k: g for k, g in scored.groupby(["source_table", "source_column"])}
    for p in props:
        p.run_id = run_id
    out = []
    with h.session() as s, s.begin():
        items = mapping.queue(s, props, config, get, model_evaluated=model_evaluated)
        for p, item in zip(props, items, strict=True):
            pid = uuid.uuid4()
            pl = p.payload
            s.execute(
                text(
                    "INSERT INTO mapping.proposals (proposal_id, run_id, source_table, source_column, "
                    "target_table, target_column, features, confidence, margin, model_version_id, "
                    "review_item_id, routed_to) "
                    "VALUES (:id, :r, :st, :sc, :tt, :tc, CAST(:f AS jsonb), :c, :m, :v, :i, :to)"
                ),
                {
                    "id": pid,
                    "r": run_id,
                    "st": pl["source_table"],
                    "sc": pl["source_column"],
                    "tt": pl["target_table"],
                    "tc": pl["target_column"],
                    "f": json.dumps(pl["features"]),
                    "c": p.confidence,
                    "m": pl["margin"],
                    "v": pl["model_version"],
                    "i": item.id,
                    "to": "rule" if item.status == "auto_approved" else "person",
                },
            )
            cands = by_source[(pl["source_table"], pl["source_column"])]
            s.execute(
                text(
                    "INSERT INTO mapping.candidates (proposal_id, run_id, target_table, target_column, "
                    "features, confidence) VALUES (:p, :r, :tt, :tc, CAST(:f AS jsonb), :c)"
                ),
                [
                    {
                        "p": pid,
                        "r": run_id,
                        "tt": c.target_table,
                        "tc": c.target_column,
                        "f": json.dumps({f: float(getattr(c, f)) for f in FEATURES}),
                        "c": float(c.confidence),
                    }
                    for c in cands.itertuples(index=False)
                ],
            )
            out.append(
                {
                    "proposal_id": pid,
                    "review_item_id": item.id,
                    "status": item.status,
                    **pl,
                    "confidence": p.confidence,
                    "risk": p.risk,
                }
            )
    return out


# ----------------------------------------------------------------------------- warehouse (Gold) and reporting


def load_warehouse(
    control: Any, h: TenantHandle, run_id: uuid.UUID, entity: str, df: pd.DataFrame, review_item_id: uuid.UUID
) -> str:
    with h.session() as s:
        review.require_approved(s, review_item_id)
    ensure_schema(control, h, "warehouse", run_id)
    name = _ident(entity)
    with h.engine.begin() as conn:
        cols = _create_text_table(conn, "warehouse", name, list(df.columns))
        _insert_frame(conn, "warehouse", name, cols, df, run_id)
        register_table(conn, schema="warehouse", table=name, layer="gold", run_id=run_id, columns=cols)
        conn.execute(
            text(
                "INSERT INTO warehouse.loads (run_id, entity, rows, review_item_id) VALUES (:r, :e, :n, :i)"
            ),
            {"r": run_id, "e": name, "n": len(df), "i": review_item_id},
        )
    return name


def report_row_count(control: Any, h: TenantHandle, run_id: uuid.UUID, entity: str) -> int:
    """A grounded report number: a stored SELECT over Gold, its result stored with the run."""
    ensure_schema(control, h, "reporting", run_id)
    sql = f"SELECT count(*) AS n FROM warehouse.{quote_ident(_ident(entity))} WHERE run_id = :run_id"  # noqa: S608
    with h.engine.begin() as conn:
        qid = conn.execute(
            text("INSERT INTO reporting.stored_queries (run_id, name, sql) VALUES (:r, :n, :s) RETURNING id"),
            {"r": run_id, "n": f"row_count_{entity}", "s": sql},
        ).scalar_one()
        n = int(conn.execute(text(sql), {"run_id": run_id}).scalar_one())
        conn.execute(
            text(
                "INSERT INTO reporting.results (run_id, query_id, result) VALUES (:r, :q, CAST(:j AS jsonb))"
            ),
            {"r": run_id, "q": qid, "j": json.dumps({"n": n})},
        )
    return n
