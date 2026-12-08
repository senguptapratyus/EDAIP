"""Background jobs run by RQ workers (`rq worker edaip`)."""

from __future__ import annotations

from functools import lru_cache

from redis import Redis
from rq import Queue

from app.core.settings import get_settings

QUEUE_NAME = "edaip"


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url, socket_timeout=3, socket_connect_timeout=3)


def get_queue() -> Queue:
    return Queue(QUEUE_NAME, connection=get_redis())
