"""Bronze store: content-addressed, write-once, never deleted."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import ClientError

from app.core.settings import REPO_ROOT
from app.repositories.bronze_store import BronzeIntegrityError, BronzeStore, bronze_key, sha256_hex


class FakeS3:
    """Just enough of the S3 API, including If-None-Match: * on put."""

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, Any]] = {}
        self.puts = 0

    def _err(self, code: str) -> ClientError:
        return ClientError({"Error": {"Code": code}}, "op")

    def head_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        if Key not in self.objects:
            raise self._err("404")
        o = self.objects[Key]
        return {"ETag": o["etag"], "ContentLength": len(o["body"]), "Metadata": o["meta"]}

    def put_object(self, Bucket: str, Key: str, Body: bytes, IfNoneMatch: str | None = None, **kw: Any):
        if IfNoneMatch == "*" and Key in self.objects:
            raise self._err("PreconditionFailed")
        self.puts += 1
        etag = f'"{sha256_hex(Body)[:32]}"'
        self.objects[Key] = {"body": Body, "meta": kw.get("Metadata", {}), "etag": etag}
        return {"ETag": self.objects[Key]["etag"]}

    def get_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        import io

        return {"Body": io.BytesIO(self.objects[Key]["body"])}


@pytest.fixture()
def store() -> BronzeStore:
    return BronzeStore(client=FakeS3(), bucket="bronze")


SRC = uuid.UUID("00000000-0000-4000-8000-000000000001")


def test_key_is_content_addressed():
    sha = sha256_hex(b"a,b\n1,2\n")
    assert bronze_key(SRC, sha, ".CSV") == f"bronze/{SRC}/{sha}.csv"


@pytest.mark.parametrize("ext", ["../x", "c/sv", "", "a" * 11, "csv;rm"])
def test_unsafe_extensions_are_refused(ext):
    with pytest.raises(ValueError):
        bronze_key(SRC, "0" * 64, ext)


def test_second_put_of_same_content_writes_nothing(store):
    first = store.put(SRC, b"a,b\n1,2\n", "csv", "text/csv")
    second = store.put(SRC, b"a,b\n1,2\n", "csv", "text/csv")
    assert first.created and not second.created
    assert (first.key, first.etag, first.sha256) == (second.key, second.etag, second.sha256)
    assert store._client.puts == 1


class RacingS3(FakeS3):
    """Another writer lands the object between our existence check and our put."""

    def __init__(self) -> None:
        super().__init__()
        self.heads = 0

    def head_object(self, Bucket: str, Key: str) -> dict[str, Any]:
        self.heads += 1
        if self.heads == 1:
            raise self._err("404")
        return super().head_object(Bucket, Key)


def test_race_on_the_same_key_reuses_the_winner():
    client = RacingS3()
    store = BronzeStore(client=client)
    data = b"x"
    key = bronze_key(SRC, sha256_hex(data), "bin")
    client.objects[key] = {"body": data, "meta": {"sha256": sha256_hex(data)}, "etag": '"winner"'}
    result = store.put(SRC, data, "bin")
    assert not result.created and result.etag == '"winner"'
    assert client.puts == 0


def test_existing_object_with_other_content_is_an_integrity_error(store):
    data = b"real"
    key = bronze_key(SRC, sha256_hex(data), "bin")
    store._client.objects[key] = {"body": b"tampered", "meta": {"sha256": "f" * 64}, "etag": '"t"'}
    with pytest.raises(BronzeIntegrityError):
        store.put(SRC, data, "bin")


def test_ocr_output_sits_beside_its_source(store):
    src = store.put(SRC, b"%PDF-1.7 fake", "pdf", "application/pdf")
    out = store.put_ocr_output(src.key, {"pages": [{"text": "Invoice"}]})
    assert out.key == src.key.removesuffix(".pdf") + ".ocr.json"
    assert not store.put_ocr_output(src.key, {"pages": [{"text": "Invoice"}]}).created


def test_verify_detects_changed_bytes(store):
    obj = store.put(SRC, b"abc", "txt")
    assert store.verify(obj.key, obj.sha256)
    store._client.objects[obj.key]["body"] = b"abd"
    assert not store.verify(obj.key, obj.sha256)


def test_bronze_store_has_no_delete_or_overwrite_operation():
    public = {name for name in dir(BronzeStore) if not name.startswith("_")}
    assert public == {"head", "put", "put_ocr_output", "get", "verify"}


def test_no_code_deletes_from_object_storage():
    pattern = re.compile(r"\.(delete_object|delete_objects|delete_bucket|remove_object)\s*\(")
    offenders = []
    for root in (REPO_ROOT / "backend" / "app", REPO_ROOT / "packages"):
        for path in Path(root).rglob("*.py"):
            if pattern.search(path.read_text(encoding="utf-8", errors="ignore")):
                offenders.append(str(path.relative_to(REPO_ROOT)))
    assert offenders == []
