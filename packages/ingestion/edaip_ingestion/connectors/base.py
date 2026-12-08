"""One interface for every connector: test the connection, discover the schema, extract raw items.

Connectors only read. What they return is stored in Bronze exactly as extracted.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ConnectionTest:
    ok: bool
    detail: str


@dataclass(frozen=True)
class TableSchema:
    name: str
    columns: list[str]
    note: str = ""


@dataclass
class Extracted:
    """One raw item to land in Bronze."""

    name: str
    data: bytes
    # Facts about how it was obtained (URL, query, licence...). No secrets.
    meta: dict[str, Any] = field(default_factory=dict)


class Connector(Protocol):
    connector_id: str
    version: str

    def test_connection(self) -> ConnectionTest: ...

    def discover_schema(self) -> list[TableSchema]: ...

    def extract(self) -> Iterator[Extracted]: ...
