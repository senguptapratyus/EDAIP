"""S3-compatible object storage (MinIO locally) for the Bronze and Silver layers."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.settings import get_settings

log = logging.getLogger(__name__)


@lru_cache
def get_s3_client() -> Any:
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=s.s3_endpoint,
        aws_access_key_id=s.s3_access_key.get_secret_value(),
        aws_secret_access_key=s.s3_secret_key.get_secret_value(),
        region_name=s.s3_region,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=3,
            read_timeout=10,
            retries={"max_attempts": 2, "mode": "standard"},
        ),
    )


def ensure_buckets(client: Any = None) -> list[str]:
    """Create the platform buckets if missing. Returns the names it created."""
    client = client or get_s3_client()
    created = []
    for bucket in get_settings().buckets:
        try:
            client.head_bucket(Bucket=bucket)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchBucket", "NotFound"):
                client.create_bucket(Bucket=bucket)
                created.append(bucket)
            else:
                raise
    if created:
        log.info("created buckets: %s", ", ".join(created))
    return created
