"""Integration tests run against the real PostgreSQL / Redis from `docker compose up`.

They use a separate database (`<db>_test`) that is dropped and rebuilt with Alembic for each
test session. Set EDAIP_TEST_DATABASE_URL (and EDAIP_TEST_REDIS_URL for queue tests); the
`scripts/test_integration.py` helper does this from your .env. If unset, tests are skipped.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

TEST_DB_URL = os.environ.get("EDAIP_TEST_DATABASE_URL")
BACKEND_DIR = Path(__file__).resolve().parents[2]

INTEGRATION_DIR = Path(__file__).resolve().parent


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test in this folder `integration` (a conftest `pytestmark` does not propagate)."""
    for item in items:
        if INTEGRATION_DIR in Path(str(item.fspath)).resolve().parents:
            item.add_marker(pytest.mark.integration)


def _require_db() -> str:
    if not TEST_DB_URL:
        pytest.skip(
            "EDAIP_TEST_DATABASE_URL not set (start docker compose and use scripts/test_integration.py)"
        )
    return TEST_DB_URL


@pytest.fixture(scope="session")
def db_url() -> str:
    url = _require_db()
    parsed = make_url(url)
    admin = create_engine(
        parsed.set(database="postgres"), isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 5}
    )
    try:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{parsed.database}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{parsed.database}"'))
    except Exception as exc:
        pytest.skip(f"PostgreSQL not reachable for integration tests: {type(exc).__name__}")
    finally:
        admin.dispose()

    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")

    os.environ["EDAIP_DATABASE_URL"] = url
    os.environ["EDAIP_ENV"] = "dev"
    from app.core import db as core_db
    from app.core import settings as core_settings

    core_settings.get_settings.cache_clear()
    core_db.get_engine.cache_clear()
    core_db.get_sessionmaker.cache_clear()
    return url


@pytest.fixture()
def session(db_url: str) -> Iterator[Session]:
    engine = create_engine(db_url)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield s
    finally:
        s.rollback()
        s.close()
        engine.dispose()


@pytest.fixture()
def client(db_url: str):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


@pytest.fixture(scope="session")
def control_url(db_url: str) -> str:
    """A fresh control-plane database (`<db>_control`), migrated and seeded like production."""
    parsed = make_url(db_url)
    url = parsed.set(database=f"{parsed.database}_control").render_as_string(hide_password=False)
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{parsed.database}_control" WITH (FORCE)'))
    admin.dispose()

    from app.core.control_db import init_control_plane

    init_control_plane(url)
    os.environ["EDAIP_CONTROL_DATABASE_URL"] = url
    return url


@pytest.fixture()
def control_session(control_url: str) -> Iterator[Session]:
    engine = create_engine(control_url)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield s
    finally:
        s.rollback()
        s.close()
        engine.dispose()


@pytest.fixture(scope="session")
def bronze_test_store():
    """A BronzeStore on a separate `bronze-test` bucket of the compose MinIO.

    Emptied at the end of the session. That cleanup is test-only code and the only place that
    deletes objects; the application has no delete operation.
    """
    endpoint = os.environ.get("EDAIP_TEST_S3_ENDPOINT")
    if not endpoint or not os.environ.get("EDAIP_TEST_S3_ACCESS_KEY"):
        pytest.skip("EDAIP_TEST_S3_* not set (use scripts/test_integration.py)")
    import boto3
    from botocore.config import Config

    from app.repositories.bronze_store import BronzeStore

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ["EDAIP_TEST_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ.get("EDAIP_TEST_S3_SECRET_KEY", ""),
        region_name="us-east-1",
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, connect_timeout=3),
    )
    bucket = "bronze-test"
    try:
        client.create_bucket(Bucket=bucket)
    except client.exceptions.BucketAlreadyOwnedByYou:
        pass
    except Exception as exc:
        pytest.skip(f"MinIO not reachable for integration tests: {type(exc).__name__}")
    yield BronzeStore(client=client, bucket=bucket)
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
        if keys:
            client.delete_objects(Bucket=bucket, Delete={"Objects": keys})
