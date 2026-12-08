"""Bronze store against the real MinIO: re-ingesting leaves Bronze byte-identical."""

from __future__ import annotations

import uuid

import pytest
from botocore.exceptions import ClientError

from app.repositories.bronze_store import sha256_hex

FILES = {
    "customers.csv": ("csv", b"id,name,city\n1,Asha,Pune\n2,Ravi,Kochi\n"),
    "notes.json": ("json", b'[{"id": 1, "note": "fake"}]'),
    "blob.bin": ("bin", bytes(range(256)) * 4),
}


def _snapshot(store, keys):
    return {k: (store.head(k)["ETag"], store.get(k)) for k in keys}


def test_reingest_leaves_bronze_byte_identical(bronze_test_store):
    store = bronze_test_store
    source = uuid.uuid4()
    first = {n: store.put(source, data, ext) for n, (ext, data) in FILES.items()}
    assert all(o.created for o in first.values())
    before = _snapshot(store, [o.key for o in first.values()])

    second = {n: store.put(source, data, ext) for n, (ext, data) in FILES.items()}
    assert not any(o.created for o in second.values())
    assert {n: o.key for n, o in first.items()} == {n: o.key for n, o in second.items()}
    after = _snapshot(store, [o.key for o in first.values()])
    assert before == after
    for name, (_, data) in FILES.items():
        assert store.verify(first[name].key, sha256_hex(data))

    listed = store._client.list_objects_v2(Bucket=store.bucket, Prefix=f"bronze/{source}/")
    assert listed["KeyCount"] == len(FILES)


def test_minio_refuses_to_replace_an_existing_key(bronze_test_store):
    """The write-once guarantee comes from the object store, not only from our existence check."""
    store = bronze_test_store
    obj = store.put(uuid.uuid4(), b"original", "txt")
    with pytest.raises(ClientError) as exc:
        store._client.put_object(Bucket=store.bucket, Key=obj.key, Body=b"replacement", IfNoneMatch="*")
    assert exc.value.response["Error"]["Code"] in ("PreconditionFailed", "412")
    assert store.get(obj.key) == b"original"
