"""Stage 2 against the compose PostgreSQL and MinIO: Bronze unchanged, G2 rules, no collection before G1."""

from __future__ import annotations

import io
import uuid

import httpx
import openpyxl
import pytest
from sqlalchemy import select, text

from app.core.config_files import get_config
from app.models import AuditEvent, BronzeObject, IngestionRunObject, ReviewItem, Source
from app.services import ingestion, review, topics
from edaip_ingestion.detect import UnsupportedFileError
from edaip_ingestion.fetch import PoliteFetcher


@pytest.fixture()
def config(db_url):
    return get_config()


def _csv(tag: str) -> bytes:
    return f"id,city,tag\n1,Pune,{tag}\n2,Kochi,{tag}\n".encode()


def _xlsx(tag: str) -> bytes:
    wb = openpyxl.Workbook()
    wb.active.append(["sku", "qty"])
    wb.active.append([tag, 3])
    wb.create_sheet("Other").append(["x"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_clean_upload_is_rule_approved_at_g2(session, config, bronze_test_store):
    run = ingestion.ingest_upload(
        session, bronze_test_store, "cities.csv", _csv(uuid.uuid4().hex), "tester", config
    )
    session.commit()
    item = session.get(ReviewItem, run.review_item_id)
    assert (item.gate, item.status, item.decided_by) == ("G2", "auto_approved", f"rule:{ingestion.G2_RULE}")
    obj_id = uuid.UUID(item.payload["items"][0]["bronze_object_id"])
    obj = ingestion.require_landed(session, obj_id)
    assert (obj.row_count, obj.delimiter, obj.encoding) == (2, ",", "utf-8")


def test_excel_lands_once_with_every_sheet(session, config, bronze_test_store):
    run = ingestion.ingest_upload(
        session, bronze_test_store, "stock.xlsx", _xlsx(uuid.uuid4().hex), "t", config
    )
    session.commit()
    obj = session.scalar(
        select(BronzeObject).join(IngestionRunObject).where(IngestionRunObject.run_id == run.id)
    )
    assert obj.sheet_names == ["Sheet", "Other"] and obj.object_key.endswith(".xlsx")


def test_reingest_links_the_existing_object_and_bronze_is_unchanged(session, config, bronze_test_store):
    data = _csv(uuid.uuid4().hex)
    first = ingestion.ingest_upload(session, bronze_test_store, "a.csv", data, "tester", config)
    session.commit()
    obj = session.scalar(
        select(BronzeObject).join(IngestionRunObject).where(IngestionRunObject.run_id == first.id)
    )
    etag = bronze_test_store.head(obj.object_key)["ETag"]

    second = ingestion.ingest_upload(session, bronze_test_store, "a-again.csv", data, "tester", config)
    session.commit()
    link = session.scalar(select(IngestionRunObject).where(IngestionRunObject.run_id == second.id))
    assert link.bronze_object_id == obj.id and link.duplicate
    assert bronze_test_store.head(obj.object_key)["ETag"] == etag
    assert bronze_test_store.verify(obj.object_key, obj.sha256)
    count = session.scalar(text("SELECT count(*) FROM bronze_object WHERE sha256 = :s"), {"s": obj.sha256})
    assert count == 1
    assert session.scalar(
        select(AuditEvent.id).where(
            AuditEvent.action == "bronze.duplicate", AuditEvent.entity_id == str(obj.id)
        )
    )


def test_personal_data_makes_g2_a_high_risk_human_decision(session, config, bronze_test_store):
    tag = uuid.uuid4().hex[:6]
    data = f"customer_name,email\nAsha K,asha{tag}@example.com\nRavi M,ravi@example.org\n".encode()
    run = ingestion.ingest_upload(session, bronze_test_store, "people.csv", data, "tester", config)
    session.commit()
    item = session.get(ReviewItem, run.review_item_id)
    assert (item.status, item.risk) == ("pending", "high")
    assert "personal data" in item.summary
    assert "asha" not in str(item.payload)  # kinds and counts only
    with pytest.raises(review.NotApprovedError):
        ingestion.require_landed(session, uuid.UUID(item.payload["items"][0]["bronze_object_id"]))


def test_refused_upload_stores_nothing(session, config, bronze_test_store):
    with pytest.raises(UnsupportedFileError):
        ingestion.ingest_upload(session, bronze_test_store, "x.csv", b"MZ\x90\x00binary", "tester", config)
    session.rollback()


def test_drop_at_g2_flags_the_object_and_keeps_bronze(session, config, bronze_test_store):
    data = f"customer_name\nAsha {uuid.uuid4().hex[:4]}\n".encode()
    run = ingestion.ingest_upload(session, bronze_test_store, "p.csv", data, "tester", config)
    session.commit()
    item = session.get(ReviewItem, run.review_item_id)
    oid = uuid.UUID(item.payload["items"][0]["bronze_object_id"])
    ingestion.exclude_objects(session, run.id, [oid], "reviewer", "not needed")
    review.decide(session, item.id, "approve", "reviewer", "checked: names are fake test data", config)
    session.commit()
    obj = session.get(BronzeObject, oid)
    assert obj.excluded and bronze_test_store.verify(obj.object_key, obj.sha256)
    with pytest.raises(review.NotApprovedError, match="dropped"):
        ingestion.require_landed(session, oid)


def _topic_source(session, config):
    t = topics.create_topic(session, "GDP of India", "tester", config, chat=None)
    session.commit()
    return session.scalars(select(Source).where(Source.topic_request_id == t.id)).one(), t


def _wb_fetcher() -> tuple[PoliteFetcher, list[str]]:
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/v2/sources/2/indicators":
            return httpx.Response(
                200, json=[{"page": 1, "pages": 1}, [{"id": "NY.GDP.MKTP.CD", "name": "GDP (current US$)"}]]
            )
        rows = [{"countryiso3code": "IND", "date": "2021", "value": 3.1e12, "tag": uuid.uuid4().hex}]
        return httpx.Response(200, json=[{"page": 1, "pages": 1}, rows])

    return PoliteFetcher(
        "EDAIP-test", transport=httpx.MockTransport(handler), min_interval=0.1, sleep=lambda s: None
    ), calls


def test_no_collection_before_g1(session, config, bronze_test_store):
    src, _ = _topic_source(session, config)
    fetcher, calls = _wb_fetcher()
    with pytest.raises(review.NotApprovedError):
        ingestion.collect_source(session, bronze_test_store, src.id, "tester", config, fetcher)
    assert calls == []  # not even robots.txt was requested
    session.rollback()


def test_worldbank_collection_after_g1(session, config, bronze_test_store):
    src, t = _topic_source(session, config)
    item = review.decide(session, t.review_item_id, "approve", "reviewer", None, config)
    topics.apply_g1_decision(session, item, "reviewer")
    session.commit()
    fetcher, _ = _wb_fetcher()
    run = ingestion.collect_source(session, bronze_test_store, src.id, "tester", config, fetcher)
    session.commit()
    assert run.status == "succeeded" and run.rows == 1
    obj = session.scalar(select(BronzeObject).where(BronzeObject.run_id == run.id))
    assert obj.meta["licence"] == "CC BY 4.0" and obj.meta["url"].startswith("https://api.worldbank.org/")
    assert session.get(ReviewItem, run.review_item_id).status == "auto_approved"


def test_database_source_reads_a_table_and_forgets_session_credentials(
    session, config, bronze_test_store, db_url
):
    from sqlalchemy.engine import make_url

    table = f"fake_{uuid.uuid4().hex[:8]}"
    session.execute(text(f"CREATE TABLE {table} (id int, city text)"))
    session.execute(text(f"INSERT INTO {table} VALUES (1, 'Pune'), (2, 'Kochi'), (3, 'Agra')"))
    session.commit()
    u = make_url(db_url)
    src = ingestion.add_database_source(
        session,
        "tester",
        engine="postgres",
        host=u.host,
        port=u.port or 5432,
        database=u.database,
        username=u.username,
        password=u.password,
        table=table,
        row_limit=2,
    )
    session.commit()
    assert src.connection_secret and u.password not in src.connection_secret
    run = ingestion.collect_source(session, bronze_test_store, src.id, "tester", config)
    session.commit()
    obj = session.scalar(select(BronzeObject).where(BronzeObject.run_id == run.id))
    assert obj.row_count == 2 and "LIMIT 2" in obj.meta["query"]
    assert session.get(Source, src.id).connection_secret is None
    assert u.password not in str(obj.meta)
    session.execute(text(f"DROP TABLE {table}"))
    session.commit()
