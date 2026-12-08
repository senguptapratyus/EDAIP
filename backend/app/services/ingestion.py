"""Stage 2: land raw items in Bronze and propose the landed data at G2.

- Web/API sources run only after G1 approval (`topics.require_source_approved`). The user's own
  uploads and databases are sources the user supplied themselves, so they need no G1; their landed
  data still goes through G2 like everything else.
- Each item is checked by content type, previewed read-only, checked for personal data and stored
  write-once. Content already in Bronze is linked, not stored again (audit `bronze.duplicate`).
- One G2 item per run. A fixed rule approves it only when every check is within limits; personal
  data makes it high risk (a person must decide, with a typed reason). A person may drop items from
  the pipeline while G2 is pending; dropping sets a flag and never touches Bronze.
- Later stages use only objects with an approved G2 and not dropped (`require_landed`).
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core import security
from app.core.config_files import PlatformConfig
from app.core.redaction import redact_text
from app.models import BronzeObject, IngestionRun, IngestionRunObject, ReviewItem, Source
from app.repositories.bronze_store import BronzeStore, sha256_hex
from app.services import audit, review, topics
from edaip_ingestion.connectors.base import Connector, Extracted
from edaip_ingestion.connectors.sql import DRIVERS, SqlConnector
from edaip_ingestion.connectors.upload import UploadConnector
from edaip_ingestion.connectors.worldbank import WorldBankConnector
from edaip_ingestion.detect import DOCUMENT, TABULAR, UnsupportedFileError, detect
from edaip_ingestion.fetch import PoliteFetcher
from edaip_ingestion.pii import detect_pii
from edaip_ingestion.preview import preview

log = logging.getLogger(__name__)
COLLECTOR_VERSION = "edaip-ingestion@0.1"
G2_RULE = "g2.within_limits"


class IngestionError(RuntimeError):
    pass


@dataclass
class ItemOutcome:
    name: str
    object_id: uuid.UUID | None = None
    duplicate: bool = False
    issues: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- landing


def land(
    session: Session, store: BronzeStore, source: Source, run: IngestionRun, item: Extracted, actor: str
) -> ItemOutcome:
    out = ItemOutcome(item.name)
    try:
        detected = detect(item.data, item.name)
    except UnsupportedFileError as exc:
        out.issues.append(f"refused: {exc}")
        audit.append(
            session,
            actor=actor,
            action="bronze.refused",
            entity_type="ingestion_run",
            entity_id=str(run.id),
            details={"name": item.name, "reason": str(exc), "size": len(item.data)},
        )
        return out
    if detected.name_mismatch:
        out.issues.append(detected.name_mismatch)

    sha = sha256_hex(item.data)
    existing = session.scalar(select(BronzeObject).where(BronzeObject.sha256 == sha))
    if existing is not None:
        out.object_id, out.duplicate = existing.id, True
        if session.get(IngestionRunObject, (run.id, existing.id)) is None:
            session.add(
                IngestionRunObject(
                    run_id=run.id, bronze_object_id=existing.id, duplicate=True, original_name=item.name
                )
            )
        audit.append(
            session,
            actor=actor,
            action="bronze.duplicate",
            entity_type="bronze_object",
            entity_id=str(existing.id),
            details={"run": str(run.id), "name": item.name, "sha256": sha, "meta": item.meta},
        )
        return out

    p = None
    if detected.kind in TABULAR:
        try:
            p = preview(item.data, detected.kind, n=0)
        except Exception as exc:  # a file we can't parse is still landed raw, and flagged
            out.issues.append(f"could not be read as {detected.kind}: {type(exc).__name__}")
    pii: list[dict[str, Any]] = []
    for t in p.tables if p else []:
        pii += [f.as_dict() for f in detect_pii(t.columns, t.sample, t.name)]
    if pii:
        out.issues.append(
            "personal data: " + ", ".join(sorted({f"{f['column']} ({f['kind']})" for f in pii}))
        )

    stored = store.put(source.id, item.data, detected.ext, detected.mime)
    obj = BronzeObject(
        source_id=source.id,
        run_id=run.id,
        object_key=stored.key,
        sha256=stored.sha256,
        size=stored.size,
        content_type=detected.mime,
        original_name=item.name[:500],
        encoding=p.encoding if p else None,
        delimiter=p.delimiter if p else None,
        sheet_names=p.sheet_names if p else [],
        row_count=p.row_count if p else None,
        column_count=p.column_count if p else None,
        pii_flags=pii,
        meta={**item.meta, "kind": detected.kind, "collector": COLLECTOR_VERSION},
        needs_ocr=detected.kind in DOCUMENT,
    )
    session.add(obj)
    session.flush()
    session.add(IngestionRunObject(run_id=run.id, bronze_object_id=obj.id, original_name=item.name[:500]))
    out.object_id = obj.id
    audit.append(
        session,
        actor=actor,
        action="bronze.landed",
        entity_type="bronze_object",
        entity_id=str(obj.id),
        details={
            "run": str(run.id),
            "key": stored.key,
            "sha256": stored.sha256,
            "size": stored.size,
            "kind": detected.kind,
            "rows": obj.row_count,
            "pii": [f"{f['column']}:{f['kind']}" for f in pii],
            "meta": item.meta,
        },
    )
    return out


def _run(session: Session, source: Source, actor: str) -> IngestionRun:
    run = IngestionRun(
        source_id=source.id,
        status="running",
        started_at=datetime.now(UTC),
        collector_version=COLLECTOR_VERSION,
        created_by=actor,
    )
    session.add(run)
    session.flush()
    audit.append(
        session,
        actor=actor,
        action="ingestion.started",
        entity_type="ingestion_run",
        entity_id=str(run.id),
        details={"source": str(source.id), "connector": source.connector},
    )
    return run


def _collect(
    session: Session,
    store: BronzeStore,
    source: Source,
    connector: Connector,
    actor: str,
    config: PlatformConfig,
) -> IngestionRun:
    run = _run(session, source, actor)
    outcomes: list[ItemOutcome] = []
    try:
        for item in connector.extract():
            outcomes.append(land(session, store, source, run, item, actor))
        run.status = "succeeded"
    except Exception as exc:
        # Keep what landed; record the failure without credentials or internals.
        run.status = "failed"
        run.error = redact_text(f"{type(exc).__name__}: {exc}")[:500]
        log.warning("ingestion run %s failed: %s", run.id, run.error)
    run.finished_at = datetime.now(UTC)
    objects = _run_objects(session, run.id)
    run.rows = sum(o.row_count or 0 for o, _ in objects)
    run.bytes = sum(o.size for o, _ in objects)
    audit.append(
        session,
        actor=actor,
        action=f"ingestion.{run.status}",
        entity_type="ingestion_run",
        entity_id=str(run.id),
        details={"items": len(outcomes), "rows": run.rows, "bytes": run.bytes, "error": run.error},
    )
    propose_g2(session, run, outcomes, config)
    return run


def _run_objects(session: Session, run_id: uuid.UUID) -> list[tuple[BronzeObject, IngestionRunObject]]:
    rows = session.execute(
        select(BronzeObject, IngestionRunObject)
        .join(IngestionRunObject, IngestionRunObject.bronze_object_id == BronzeObject.id)
        .where(IngestionRunObject.run_id == run_id)
        .order_by(IngestionRunObject.original_name)
    ).all()
    return [(o, ro) for o, ro in rows]


# --------------------------------------------------------------------------- G2


def propose_g2(
    session: Session, run: IngestionRun, outcomes: list[ItemOutcome], config: PlatformConfig
) -> ReviewItem:
    source = session.get(Source, run.source_id)
    assert source is not None
    objects = _run_objects(session, run.id)
    issues = [f"{o.name}: {i}" for o in outcomes for i in o.issues]
    if run.status == "failed":
        issues.append(f"run failed: {run.error}")
    if not objects:
        issues.append("nothing landed")
    for obj, _ in objects:
        if obj.meta.get("kind") in TABULAR and not obj.row_count:
            issues.append(f"{obj.original_name}: no rows")
    has_pii = any(obj.pii_flags for obj, _ in objects)
    items = [
        {
            "bronze_object_id": str(obj.id),
            "name": ro.original_name,
            "key": obj.object_key,
            "kind": obj.meta.get("kind"),
            "size": obj.size,
            "rows": obj.row_count,
            "columns": obj.column_count,
            "sheets": obj.sheet_names,
            "pii": obj.pii_flags,
            "duplicate": ro.duplicate,
            "needs_ocr": obj.needs_ocr,
            "sha256": obj.sha256,
        }
        for obj, ro in objects
    ]
    passed = not issues and not has_pii
    item = review.create(
        session,
        review.Proposal(
            gate="G2",
            stage="ingestion",
            kind="ingestion.landed",
            title=f"Landed data from {source.name}: {len(objects)} item(s), {run.rows or 0} rows",
            summary=(
                "All checks within limits."
                if passed
                else "Needs a person: "
                + "; ".join(issues + (["personal data detected"] if has_pii else []))[:900]
            ),
            payload={
                "run_id": str(run.id),
                "source_id": str(source.id),
                "connector": source.connector,
                "licence": source.licence,
                "items": items,
                "issues": issues,
            },
            affected_row_count=run.rows or 0,
            risk="high" if has_pii else "low",
            proposed_by=COLLECTOR_VERSION,
        ),
        config,
        auto_rule=G2_RULE,
        rule_check=(passed, f"{G2_RULE}: types known, rows present, no personal data, run succeeded"),
    )
    run.review_item_id = item.id
    return item


def exclude_objects(
    session: Session, run_id: uuid.UUID, object_ids: list[uuid.UUID], actor: str, reason: str
) -> int:
    """G2 'drop': leave these objects out of the pipeline. Bronze itself is not touched."""
    run = session.get(IngestionRun, run_id)
    if run is None or run.review_item_id is None:
        raise IngestionError("run not found or not yet proposed for G2")
    item = session.get(ReviewItem, run.review_item_id)
    if item is None or item.status != "pending":
        raise IngestionError("items can only be dropped while the run's G2 review is pending")
    linked = {o.id: o for o, _ in _run_objects(session, run_id)}
    unknown = [str(i) for i in object_ids if i not in linked]
    if unknown:
        raise IngestionError(f"not part of this run: {', '.join(unknown)}")
    if not reason.strip():
        raise IngestionError("say why the items are dropped")
    for oid in object_ids:
        obj = linked[oid]
        obj.excluded = True
        obj.excluded_review_id = item.id
        audit.append(
            session,
            actor=actor,
            action="bronze.excluded",
            entity_type="bronze_object",
            entity_id=str(oid),
            details={"run": str(run_id), "review_item": str(item.id), "reason": reason.strip()},
        )
    return len(object_ids)


def require_landed(session: Session, object_id: uuid.UUID) -> BronzeObject:
    """Guard for later stages: the object was not dropped and a run that landed it passed G2."""
    obj = session.get(BronzeObject, object_id)
    if obj is None:
        raise IngestionError("Bronze object not found")
    if obj.excluded:
        raise review.NotApprovedError("this item was dropped at G2")
    review_ids = session.scalars(
        select(IngestionRun.review_item_id)
        .join(IngestionRunObject, IngestionRunObject.run_id == IngestionRun.id)
        .where(IngestionRunObject.bronze_object_id == object_id, IngestionRun.review_item_id.is_not(None))
    ).all()
    for rid in review_ids:
        item = session.get(ReviewItem, rid)
        if item is not None and item.status in review.APPROVED_STATUSES:
            return obj
    raise review.NotApprovedError("the landed data has not been approved at G2")


# --------------------------------------------------------------------------- entry points


def ingest_upload(
    session: Session, store: BronzeStore, filename: str, data: bytes, actor: str, config: PlatformConfig
) -> IngestionRun:
    """The user's own file. Raises UnsupportedFileError before anything is stored if it's refused."""
    connector = UploadConnector(filename, data, config.collection.upload.max_file_bytes)
    source = Source(
        type="upload",
        connector="upload",
        name=connector.filename,
        licence="user's own data",
        approval_status="approved",  # supplied by the user; their landed data still goes through G2
        created_by=actor,
    )
    session.add(source)
    session.flush()
    audit.append(
        session,
        actor=actor,
        action="source.uploaded",
        entity_type="source",
        entity_id=str(source.id),
        details={"name": connector.filename, "size": len(data), "kind": connector.detected.kind},
    )
    return _collect(session, store, source, connector, actor, config)


def add_database_source(
    session: Session,
    actor: str,
    *,
    engine: str,
    host: str,
    port: int,
    database: str,
    username: str,
    password: str,
    table: str,
    schema: str | None = None,
    row_limit: int = 100_000,
    save_credentials: bool = False,
) -> Source:
    """The user's own PostgreSQL/MySQL table. Credentials are stored only as a Fernet token, and
    removed after the first run unless the user chose to save them."""
    if engine not in DRIVERS:
        raise IngestionError("engine must be postgres or mysql")
    url = make_url(f"{DRIVERS[engine]}://").set(
        username=username, password=password, host=host, port=port, database=database
    )
    SqlConnector(url, table, schema, row_limit)  # validates names and limits before anything is saved
    source = Source(
        type="db",
        connector=engine,
        name=f"{database}.{schema + '.' if schema else ''}{table}",
        url_or_connection=f"{engine}://{host}:{port}/{database}",
        connection_secret=security.encrypt(password),
        params={
            "host": host,
            "port": port,
            "database": database,
            "username": username,
            "table": table,
            "schema": schema,
            "row_limit": row_limit,
            "save_credentials": save_credentials,
        },
        licence="user's own data",
        approval_status="approved",
        created_by=actor,
    )
    session.add(source)
    session.flush()
    audit.append(
        session,
        actor=actor,
        action="source.database_added",
        entity_type="source",
        entity_id=str(source.id),
        details={
            "connection": source.url_or_connection,
            "table": table,
            "save_credentials": save_credentials,
        },
    )
    return source


def build_connector(source: Source, config: PlatformConfig, fetcher: PoliteFetcher) -> Connector:
    if source.connector == "worldbank":
        p = source.params
        return WorldBankConnector(
            fetcher,
            search_terms=p.get("search_terms", []),
            indicators=p.get("indicators", []),
            countries=p.get("countries", "all"),
            date=p.get("date", "2000:2025"),
            max_indicators=int(p.get("max_indicators", 3)),
        )
    if source.connector in DRIVERS:
        if not source.connection_secret:
            raise IngestionError("credentials were not saved for this source; add it again to collect")
        p = source.params
        url = make_url(f"{DRIVERS[source.connector]}://").set(
            username=p["username"],
            password=security.decrypt(source.connection_secret),
            host=p["host"],
            port=int(p["port"]),
            database=p["database"],
        )
        return SqlConnector(url, p["table"], p.get("schema"), int(p.get("row_limit", 100_000)))
    raise IngestionError(f"no connector for {source.connector!r}")


def make_fetcher(config: PlatformConfig) -> PoliteFetcher:
    f = config.collection.fetch
    return PoliteFetcher(
        f.user_agent,
        timeout=f.timeout_seconds,
        max_bytes=f.max_response_bytes,
        min_interval=f.min_seconds_between_requests,
        robots_ttl=f.robots_cache_seconds,
    )


def collect_source(
    session: Session,
    store: BronzeStore,
    source_id: uuid.UUID,
    actor: str,
    config: PlatformConfig,
    fetcher: PoliteFetcher | None = None,
) -> IngestionRun:
    source = session.get(Source, source_id)
    if source is None:
        raise IngestionError("source not found")
    if source.type == "db":
        if source.approval_status != "approved":
            raise review.NotApprovedError("source is not approved")
    else:
        topics.require_source_approved(session, source_id)  # G1
        info = config.collection.get(source.connector)
        if info is None or not info.implemented or not info.collection_allowed:
            raise IngestionError(f"connector {source.connector!r} may not collect")
    own_fetcher = fetcher is None
    fetcher = fetcher or make_fetcher(config)
    try:
        run = _collect(session, store, source, build_connector(source, config, fetcher), actor, config)
    finally:
        if own_fetcher:
            fetcher.close()
        if source.type == "db" and not source.params.get("save_credentials"):
            source.connection_secret = None  # session-only credentials: gone after the run
            audit.append(
                session,
                actor=actor,
                action="source.credentials_discarded",
                entity_type="source",
                entity_id=str(source.id),
                details={},
            )
    return run
