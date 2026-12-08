"""A table from the user's own PostgreSQL or MySQL database: read-only, with a row limit.

The transaction is set READ ONLY in the database, so even a mistake here can't write. Only a
table name is accepted (no free SQL); it is quoted by SQLAlchemy. The exact query is recorded.
Credentials stay inside the SQLAlchemy URL object and are never put into `meta` or messages.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterator

from sqlalchemy import MetaData, Table, create_engine, inspect, select, text
from sqlalchemy.engine import URL, Connection, Engine

from edaip_ingestion.connectors.base import ConnectionTest, Extracted, TableSchema

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_$]{0,62}$")
DRIVERS = {"postgres": "postgresql+psycopg", "mysql": "mysql+pymysql"}


class SqlConnector:
    connector_id = "sql"
    version = "sql@1"

    def __init__(self, url: URL, table: str, schema: str | None = None, row_limit: int = 100_000) -> None:
        if url.get_backend_name() not in ("postgresql", "mysql"):
            raise ValueError("only PostgreSQL and MySQL are supported")
        for ident in filter(None, (table, schema)):
            if not _IDENT.match(ident):
                raise ValueError(f"not a plain table or schema name: {ident!r}")
        if not 1 <= row_limit <= 1_000_000:
            raise ValueError("row limit must be between 1 and 1,000,000")
        self.url = url
        self.table = table
        self.schema = schema
        self.row_limit = row_limit
        self._engine: Engine | None = None

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            connect_args = {"connect_timeout": 5}
            self._engine = create_engine(self.url, pool_pre_ping=True, connect_args=connect_args)
        return self._engine

    def _read_only(self, conn: Connection) -> None:
        if self.url.get_backend_name() == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
        else:
            conn.execute(text("SET SESSION TRANSACTION READ ONLY"))

    def test_connection(self) -> ConnectionTest:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return ConnectionTest(True, f"connected to {self.url.get_backend_name()} at {self.url.host}")
        except Exception as exc:  # report, don't raise: the message must not echo credentials
            return ConnectionTest(False, f"connection failed: {type(exc).__name__}")

    def discover_schema(self) -> list[TableSchema]:
        cols = inspect(self.engine).get_columns(self.table, schema=self.schema)
        return [TableSchema(self.table, [str(c["name"]) for c in cols])]

    def extract(self) -> Iterator[Extracted]:
        with self.engine.connect() as conn:
            if self.url.get_backend_name() == "mysql":
                self._read_only(conn)  # must precede the transaction in MySQL
            with conn.begin():
                if self.url.get_backend_name() == "postgresql":
                    self._read_only(conn)
                table = Table(self.table, MetaData(), schema=self.schema, autoload_with=conn)
                query = select(table).limit(self.row_limit)
                compiled = str(query.compile(conn, compile_kwargs={"literal_binds": True}))
                result = conn.execute(query)
                buf = io.StringIO()
                writer = csv.writer(buf, lineterminator="\n")
                writer.writerow(result.keys())
                rows = 0
                for row in result:
                    writer.writerow(["" if v is None else v for v in row])
                    rows += 1
        name = f"{self.schema + '.' if self.schema else ''}{self.table}.csv"
        yield Extracted(
            name,
            buf.getvalue().encode("utf-8"),
            {
                "origin": "sql",
                "backend": self.url.get_backend_name(),
                "host": self.url.host,
                "database": self.url.database,
                "query": " ".join(compiled.split()),
                "rows": rows,
                "row_limit": self.row_limit,
                "read_only": True,
            },
        )
