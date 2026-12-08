"""The Bronze layer in object storage: raw content, written once, never changed or removed.

Keys are content-addressed: `bronze/<source_id>/<sha256>.<ext>`. Writes use a conditional put
(`If-None-Match: *`), so the object store itself refuses to replace an existing key, even if two
workers race. On a repeat the existing object is checked and reused; nothing is uploaded.

This module deliberately has no delete or overwrite operation. `tests/unit/test_bronze_store.py`
checks that no code in the backend or packages calls a delete on object storage.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from typing import Any

from botocore.exceptions import ClientError

from app.repositories.object_store import get_s3_client

BRONZE_BUCKET = "bronze"
_EXT = re.compile(r"^[a-z0-9]{1,10}(\.[a-z0-9]{1,10})?$")


class BronzeIntegrityError(RuntimeError):
    """An existing Bronze object does not match the content it is supposed to hold."""


@dataclass(frozen=True)
class StoredObject:
    key: str
    sha256: str
    size: int
    etag: str
    created: bool  # False when the content was already in Bronze (nothing was written)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bronze_key(source_id: uuid.UUID, sha256: str, ext: str) -> str:
    ext = ext.lower().lstrip(".")
    if not _EXT.match(ext):
        raise ValueError(f"unsafe file extension for a Bronze key: {ext!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("sha256 must be 64 lowercase hex characters")
    return f"bronze/{source_id}/{sha256}.{ext}"


def _code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


class BronzeStore:
    def __init__(self, client: Any = None, bucket: str = BRONZE_BUCKET) -> None:
        self._client = client or get_s3_client()
        self.bucket = bucket

    def head(self, key: str) -> dict[str, Any] | None:
        try:
            return dict(self._client.head_object(Bucket=self.bucket, Key=key))
        except ClientError as exc:
            if _code(exc) in ("404", "NoSuchKey", "NotFound"):
                return None
            raise

    def _existing(self, key: str, sha: str, size: int) -> StoredObject | None:
        head = self.head(key)
        if head is None:
            return None
        stored_sha = head.get("Metadata", {}).get("sha256")
        if stored_sha != sha or head.get("ContentLength") != size:
            raise BronzeIntegrityError(f"Bronze object {key} does not match its content hash")
        return StoredObject(key=key, sha256=sha, size=size, etag=str(head["ETag"]), created=False)

    def put(
        self, source_id: uuid.UUID, data: bytes, ext: str, content_type: str = "application/octet-stream"
    ) -> StoredObject:
        """Store `data` once. Returns the existing object (created=False) if the content is already there."""
        sha = sha256_hex(data)
        return self._put_once(bronze_key(source_id, sha, ext), sha, data, content_type)

    def put_ocr_output(self, source_key: str, output: dict[str, Any]) -> StoredObject:
        """Store OCR output beside its source object as `<sha256>.ocr.json`, write-once like the rest."""
        stem, _, _ = source_key.rpartition(".")
        if not stem.startswith("bronze/"):
            raise ValueError("OCR output must sit beside a Bronze object")
        data = json.dumps(output, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return self._put_once(f"{stem}.ocr.json", sha256_hex(data), data, "application/json")

    def _put_once(self, key: str, sha: str, data: bytes, content_type: str) -> StoredObject:
        existing = self._existing(key, sha, len(data))
        if existing:
            return existing
        try:
            resp = self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                Metadata={"sha256": sha},
                IfNoneMatch="*",  # the store refuses to replace an existing key
            )
        except ClientError as exc:
            if _code(exc) in ("PreconditionFailed", "412", "ConditionalRequestConflict"):
                existing = self._existing(key, sha, len(data))
                if existing:
                    return existing
            raise
        return StoredObject(key=key, sha256=sha, size=len(data), etag=str(resp["ETag"]), created=True)

    def get(self, key: str) -> bytes:
        body = self._client.get_object(Bucket=self.bucket, Key=key)["Body"]
        try:
            return bytes(body.read())
        finally:
            body.close()

    def verify(self, key: str, sha256: str) -> bool:
        """True when the stored bytes still hash to `sha256`."""
        return sha256_hex(self.get(key)) == sha256
