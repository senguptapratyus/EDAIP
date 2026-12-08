"""Upload checks and SQL connector input validation (the live read runs in the integration tests)."""

from __future__ import annotations

import pytest
from sqlalchemy.engine import make_url

from edaip_ingestion.connectors.sql import SqlConnector
from edaip_ingestion.connectors.upload import UploadConnector
from edaip_ingestion.detect import UnsupportedFileError


def test_upload_size_limit_is_checked_before_parsing():
    with pytest.raises(UnsupportedFileError, match="limit"):
        UploadConnector("a.csv", b"x" * 2048, max_bytes=1024)


def test_upload_name_loses_any_path():
    up = UploadConnector("..\\..\\windows/evil.csv", b"a,b\n1,2\n", max_bytes=10_000)
    assert up.filename == "evil.csv"
    assert [i.name for i in up.extract()] == ["evil.csv"]


URL = make_url("postgresql+psycopg://u:p@127.0.0.1:5432/db")


@pytest.mark.parametrize("table", ["users; DROP TABLE x", "a b", "x" * 70, '"quoted"'])
def test_sql_accepts_plain_table_names_only(table):
    with pytest.raises(ValueError):
        SqlConnector(URL, table)


def test_sql_refuses_other_databases_and_silly_limits():
    with pytest.raises(ValueError):
        SqlConnector(make_url("sqlite:///x.db"), "t")
    with pytest.raises(ValueError):
        SqlConnector(URL, "t", row_limit=0)


def test_failed_connection_message_has_no_credentials():
    c = SqlConnector(make_url("postgresql+psycopg://user:hunter2@127.0.0.1:1/db"), "t")
    result = c.test_connection()
    assert not result.ok and "hunter2" not in result.detail
