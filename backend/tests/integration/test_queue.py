import os

import pytest
from redis import Redis
from rq import Queue, SimpleWorker

from app.workers import jobs

pytestmark = pytest.mark.integration


def test_job_round_trip_through_redis():
    url = os.environ.get("EDAIP_TEST_REDIS_URL")
    if not url:
        pytest.skip("EDAIP_TEST_REDIS_URL not set")
    redis = Redis.from_url(url)
    queue = Queue("edaip-test", connection=redis)
    job = queue.enqueue(jobs.ping)
    SimpleWorker([queue], connection=redis).work(burst=True)
    job.refresh()
    assert job.is_finished and job.return_value().startswith("pong")
