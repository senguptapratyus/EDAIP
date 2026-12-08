"""API v1, stages 1-3: topics and sources (G1), uploads, runs and Bronze (G2), OCR (G3).

Thin handlers: validate, call a service, commit, then queue follow-up jobs. There is no login yet:
the acting person's name comes in the request body, as in the Review Center.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config_files import PlatformConfig, get_config
from app.core.db import get_session
from app.core.llm import LlmClient
from app.models import (
    BronzeObject,
    IngestionRun,
    IngestionRunObject,
    OcrDocument,
    OcrField,
    ReviewItem,
    Source,
    TopicRequest,
)
from app.repositories.bronze_store import BronzeStore
from app.schemas.collection import (
    ActorIn,
    BronzePreviewOut,
    CorrectionIn,
    DatabaseSourceIn,
    ExcludeIn,
    JobOut,
    OcrDocumentList,
    OcrDocumentOut,
    ReviewRef,
    RunList,
    RunOut,
    SourceEditIn,
    SourceList,
    SourceOut,
    TopicIn,
    TopicList,
    TopicOut,
)
from app.services import appliers, bronze_view, ingestion, ocr, review, topics
from edaip_ingestion.detect import UnsupportedFileError

router = APIRouter(prefix="/api/v1")
SessionDep = Annotated[Session, Depends(get_session)]
ConfigDep = Annotated[PlatformConfig, Depends(get_config)]


def get_store() -> BronzeStore:
    return BronzeStore()


StoreDep = Annotated[BronzeStore, Depends(get_store)]


def _source_out(s: Source) -> dict[str, Any]:
    params = {k: v for k, v in s.params.items() if k not in ("username",)}
    return {**{c: getattr(s, c) for c in SourceOut.model_fields if hasattr(s, c)}, "params": params,
            "has_saved_credentials": bool(s.connection_secret)}  # fmt: skip


def _topic_out(session: Session, t: TopicRequest) -> dict[str, Any]:
    srcs = session.scalars(
        select(Source).where(Source.topic_request_id == t.id).order_by(Source.created_at, Source.id)
    ).all()
    return {**{c: getattr(t, c) for c in TopicOut.model_fields if c != "sources"},
            "sources": [_source_out(s) for s in srcs]}  # fmt: skip


def _bad(status: int, exc: Exception) -> HTTPException:
    return HTTPException(status_code=status, detail=str(exc))


# --- stage 1: topics and sources (G1) ----------------------------------------------------------


@router.post("/topics", response_model=TopicOut, status_code=201, tags=["topics"])
def create_topic(body: TopicIn, session: SessionDep, config: ConfigDep) -> dict[str, Any]:
    try:
        t = topics.create_topic(
            session, body.text, body.user.strip(), config, LlmClient.from_config(config.llm)
        )
    except topics.TopicError as exc:
        session.rollback()
        raise _bad(422, exc) from exc
    session.commit()
    return _topic_out(session, t)


@router.get("/topics", response_model=TopicList, tags=["topics"])
def list_topics(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    rows = session.scalars(
        select(TopicRequest).order_by(TopicRequest.created_at.desc()).limit(limit).offset(offset)
    ).all()
    total = session.scalar(select(func.count()).select_from(TopicRequest)) or 0
    return {"items": [_topic_out(session, t) for t in rows], "total": total}


@router.get("/topics/{topic_id}", response_model=TopicOut, tags=["topics"])
def get_topic(topic_id: uuid.UUID, session: SessionDep) -> dict[str, Any]:
    t = session.get(TopicRequest, topic_id)
    if t is None:
        raise HTTPException(404, "topic not found")
    return _topic_out(session, t)


@router.get("/sources", response_model=SourceList, tags=["sources"])
def list_sources(
    session: SessionDep,
    type: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> dict[str, Any]:
    q, count = select(Source), select(func.count()).select_from(Source)
    if type:
        q, count = q.where(Source.type == type), count.where(Source.type == type)
    rows = session.scalars(q.order_by(Source.created_at.desc()).limit(limit)).all()
    return {"items": [_source_out(s) for s in rows], "total": session.scalar(count) or 0}


@router.patch("/sources/{source_id}", response_model=ReviewRef, tags=["sources"])
def edit_source(
    source_id: uuid.UUID, body: SourceEditIn, session: SessionDep, config: ConfigDep
) -> dict[str, Any]:
    try:
        item = topics.edit_source(
            session,
            source_id,
            body.user.strip(),
            config,
            search_terms=body.search_terms,
            countries=body.countries,
            date=body.date,
            remove=body.remove,
        )
    except topics.TopicError as exc:
        session.rollback()
        raise _bad(409, exc) from exc
    session.commit()
    return {"review_item_id": item.id, "status": item.status}


@router.post("/sources/{source_id}/collect", response_model=JobOut, tags=["sources"])
def collect(source_id: uuid.UUID, body: ActorIn, session: SessionDep) -> dict[str, Any]:
    """Queue collection for an approved source (normally queued automatically on G1 approval)."""
    src = session.get(Source, source_id)
    if src is None:
        raise HTTPException(404, "source not found")
    try:
        if src.type != "db":
            topics.require_source_approved(session, source_id)
    except review.NotApprovedError as exc:
        raise _bad(409, exc) from exc
    ids = appliers.enqueue(
        [appliers.FollowUp("app.workers.jobs.collect_source_job", (str(src.id), body.user))]
    )
    return {"queued": bool(ids), "job_id": ids[0] if ids else None,
            "detail": "" if ids else "the job queue is not reachable"}  # fmt: skip


@router.post("/sources/database", response_model=JobOut, status_code=201, tags=["sources"])
def add_database(body: DatabaseSourceIn, session: SessionDep) -> dict[str, Any]:
    try:
        src = ingestion.add_database_source(
            session,
            body.user.strip(),
            engine=body.engine,
            host=body.host,
            port=body.port,
            database=body.database,
            username=body.username,
            password=body.password,
            table=body.table,
            schema=body.schema_name,
            row_limit=body.row_limit,
            save_credentials=body.save_credentials,
        )
    except (ingestion.IngestionError, ValueError) as exc:
        session.rollback()
        raise _bad(422, exc) from exc
    session.commit()
    ids = appliers.enqueue(
        [appliers.FollowUp("app.workers.jobs.collect_source_job", (str(src.id), body.user))]
    )
    return {"queued": bool(ids), "job_id": ids[0] if ids else None, "detail": str(src.id)}


# --- stage 2: uploads, runs, Bronze (G2) ---------------------------------------------------------


def _run_out(session: Session, run: IngestionRun, with_objects: bool = True) -> dict[str, Any]:
    src = session.get(Source, run.source_id)
    out = {c: getattr(run, c) for c in RunOut.model_fields if hasattr(run, c) and c != "objects"}
    out["source_name"] = src.name if src else ""
    out["objects"] = []
    if with_objects:
        rows = session.execute(
            select(BronzeObject, IngestionRunObject)
            .join(IngestionRunObject, IngestionRunObject.bronze_object_id == BronzeObject.id)
            .where(IngestionRunObject.run_id == run.id)
            .order_by(IngestionRunObject.original_name)
        ).all()
        out["objects"] = [
            {"object": o, "duplicate": ro.duplicate, "original_name": ro.original_name} for o, ro in rows
        ]
    return out


@router.post("/uploads", response_model=RunOut, status_code=201, tags=["ingestion"])
async def upload(
    session: SessionDep,
    config: ConfigDep,
    store: StoreDep,
    file: Annotated[UploadFile, File()],
    user: Annotated[str, Form(min_length=1, max_length=120)],
) -> dict[str, Any]:
    limit = config.collection.upload.max_file_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"file is larger than the {limit // (1024 * 1024)} MiB limit")
    try:
        run = ingestion.ingest_upload(session, store, file.filename or "upload", data, user.strip(), config)
    except UnsupportedFileError as exc:
        session.rollback()
        raise _bad(415, exc) from exc
    item = session.get(ReviewItem, run.review_item_id) if run.review_item_id else None
    followups = (
        appliers.ocr_followups(session, run.id, user) if item and item.status == "auto_approved" else []
    )
    session.commit()
    appliers.enqueue(followups)
    return _run_out(session, run)


@router.get("/runs", response_model=RunList, tags=["ingestion"])
def list_runs(
    session: SessionDep, source_id: uuid.UUID | None = None, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> dict[str, Any]:
    q, count = select(IngestionRun), select(func.count()).select_from(IngestionRun)
    if source_id:
        q, count = (
            q.where(IngestionRun.source_id == source_id),
            count.where(IngestionRun.source_id == source_id),
        )
    rows = session.scalars(q.order_by(IngestionRun.created_at.desc()).limit(limit)).all()
    return {"items": [_run_out(session, r) for r in rows], "total": session.scalar(count) or 0}


@router.get("/runs/{run_id}", response_model=RunOut, tags=["ingestion"])
def get_run(run_id: uuid.UUID, session: SessionDep) -> dict[str, Any]:
    run = session.get(IngestionRun, run_id)
    if run is None:
        raise HTTPException(404, "run not found")
    return _run_out(session, run)


@router.post("/runs/{run_id}/exclude", response_model=RunOut, tags=["ingestion"])
def exclude(run_id: uuid.UUID, body: ExcludeIn, session: SessionDep) -> dict[str, Any]:
    try:
        ingestion.exclude_objects(session, run_id, body.object_ids, body.user.strip(), body.reason)
    except ingestion.IngestionError as exc:
        session.rollback()
        raise _bad(409, exc) from exc
    session.commit()
    run = session.get(IngestionRun, run_id)
    assert run is not None
    return _run_out(session, run)


@router.get("/bronze/{object_id}/preview", response_model=BronzePreviewOut, tags=["ingestion"])
def preview_object(
    object_id: uuid.UUID,
    session: SessionDep,
    store: StoreDep,
    n: Annotated[int, Query(ge=1, le=500)] = 50,
) -> dict[str, Any]:
    """First rows, read-only. Columns flagged as personal data are masked."""
    obj = session.get(BronzeObject, object_id)
    if obj is None:
        raise HTTPException(404, "Bronze object not found")
    return bronze_view.preview_object(store, obj, n)


# --- stage 3: OCR (G3) ---------------------------------------------------------------------------


def _doc_out(session: Session, doc: OcrDocument) -> dict[str, Any]:
    obj = session.get(BronzeObject, doc.bronze_object_id)
    fields = session.scalars(
        select(OcrField).where(OcrField.document_id == doc.id).order_by(OcrField.confidence, OcrField.page)
    ).all()
    out = {c: getattr(doc, c) for c in OcrDocumentOut.model_fields if hasattr(doc, c) and c != "fields"}
    return {**out, "document_name": obj.original_name if obj else "", "fields": fields}


@router.post("/bronze/{object_id}/ocr", response_model=JobOut, tags=["ocr"])
def queue_ocr(object_id: uuid.UUID, body: ActorIn, session: SessionDep) -> dict[str, Any]:
    """Queue OCR for a landed image or PDF (normally queued automatically after G2)."""
    try:
        obj = ingestion.require_landed(session, object_id)
    except (ingestion.IngestionError, review.NotApprovedError) as exc:
        raise _bad(409, exc) from exc
    if not obj.needs_ocr:
        raise HTTPException(422, "this item is not an image or PDF")
    ids = appliers.enqueue([appliers.FollowUp("app.workers.jobs.ocr_job", (str(obj.id), body.user))])
    return {"queued": bool(ids), "job_id": ids[0] if ids else None,
            "detail": "" if ids else "the job queue is not reachable"}  # fmt: skip


@router.get("/ocr/documents", response_model=OcrDocumentList, tags=["ocr"])
def list_documents(
    session: SessionDep, status: str | None = None, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> dict[str, Any]:
    q, count = select(OcrDocument), select(func.count()).select_from(OcrDocument)
    if status:
        q, count = q.where(OcrDocument.status == status), count.where(OcrDocument.status == status)
    rows = session.scalars(q.order_by(OcrDocument.created_at.desc()).limit(limit)).all()
    return {"items": [_doc_out(session, d) for d in rows], "total": session.scalar(count) or 0}


@router.get("/ocr/documents/{doc_id}", response_model=OcrDocumentOut, tags=["ocr"])
def get_document(doc_id: uuid.UUID, session: SessionDep) -> dict[str, Any]:
    doc = session.get(OcrDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "document not found")
    return _doc_out(session, doc)


@router.get(
    "/ocr/documents/{doc_id}/pages/{page}.png",
    tags=["ocr"],
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
)
def page_image(doc_id: uuid.UUID, page: int, session: SessionDep, store: StoreDep) -> Response:
    doc = session.get(OcrDocument, doc_id)
    obj = session.get(BronzeObject, doc.bronze_object_id) if doc else None
    if doc is None or obj is None:
        raise HTTPException(404, "document not found")
    try:
        png = bronze_view.page_png(store, obj, page, str(doc.preprocessing.get("method", "ocr")))
    except IndexError as exc:
        raise HTTPException(404, "no such page") from exc
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@router.post("/ocr/fields/{field_id}/correction", response_model=ReviewRef, status_code=201, tags=["ocr"])
def correct_field(
    field_id: uuid.UUID, body: CorrectionIn, session: SessionDep, config: ConfigDep
) -> dict[str, Any]:
    try:
        item = ocr.propose_correction(session, field_id, body.value, body.user.strip(), body.reason, config)
    except ocr.OcrError as exc:
        session.rollback()
        raise _bad(422, exc) from exc
    session.commit()
    return {"review_item_id": item.id, "status": item.status}
