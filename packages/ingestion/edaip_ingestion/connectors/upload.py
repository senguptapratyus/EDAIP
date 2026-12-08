"""The user's own file. Checked by size and content type before anything else happens."""

from __future__ import annotations

from collections.abc import Iterator

from edaip_ingestion.connectors.base import ConnectionTest, Extracted, TableSchema
from edaip_ingestion.detect import Detected, UnsupportedFileError, detect
from edaip_ingestion.preview import preview


class UploadConnector:
    connector_id = "upload"
    version = "upload@1"

    def __init__(self, filename: str, data: bytes, max_bytes: int) -> None:
        if len(data) > max_bytes:
            raise UnsupportedFileError(f"file is larger than the {max_bytes // (1024 * 1024)} MiB limit")
        self.filename = filename.replace("\\", "/").rsplit("/", 1)[-1][:255] or "upload"
        self.data = data
        self.detected: Detected = detect(data, self.filename)

    def test_connection(self) -> ConnectionTest:
        return ConnectionTest(True, f"{self.detected.kind}, {len(self.data)} bytes")

    def discover_schema(self) -> list[TableSchema]:
        p = preview(self.data, self.detected.kind, n=0)
        return [TableSchema(t.name, t.columns) for t in p.tables]

    def extract(self) -> Iterator[Extracted]:
        yield Extracted(self.filename, self.data, {"origin": "upload"})
