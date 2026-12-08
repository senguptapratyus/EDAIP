"""Neon backend against a mock Neon API: no key -> clear error; existing project reused; limit kept."""

import json

import httpx
import pytest

from app.tenancy.backends import NeonBackend, TenancyConfigError


def _backend(handler, key="test-key", max_projects=3):
    return NeonBackend(
        api_base="https://neon.test/api/v2",
        region="aws-eu-central-1",
        pg_version=17,
        max_projects=max_projects,
        api_key=key,
        transport=httpx.MockTransport(handler),
    )


def test_missing_key_fails_clearly(monkeypatch):
    monkeypatch.delenv("NEON_API_KEY", raising=False)
    b = NeonBackend(api_base="https://neon.test", region="r", pg_version=17, max_projects=1)
    with pytest.raises(TenancyConfigError, match=r"NEON_API_KEY is not set.*acme-test"):
        b.provision("acme-test")


def test_existing_project_is_reused_never_duplicated():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append((req.method, req.url.path))
        assert req.headers["Authorization"] == "Bearer test-key"
        if req.url.path.endswith("/projects"):
            return httpx.Response(
                200, json={"projects": [{"id": "p-1", "name": "edaip-acme-test", "region_id": "r1"}]}
            )
        return httpx.Response(200, json={"uri": "postgresql://u:pw@host/neondb?sslmode=require"})

    got = _backend(handler).provision("acme-test")
    assert not got.created and got.neon_project_id == "p-1"
    assert got.connection_uri.startswith("postgresql+psycopg://")
    assert all(m == "GET" for m, _ in calls)


def test_project_limit_is_enforced_before_creating():
    def handler(req):
        return httpx.Response(
            200, json={"projects": [{"id": str(i), "name": f"other-{i}"} for i in range(3)]}
        )

    with pytest.raises(TenancyConfigError, match="limit"):
        _backend(handler).provision("acme-test")


def test_new_project_uses_configured_region_and_version():
    sent = {}

    def handler(req):
        if req.method == "GET":
            return httpx.Response(200, json={"projects": []})
        sent.update(json.loads(req.content))
        return httpx.Response(
            201,
            json={
                "project": {"id": "p-9", "region_id": "aws-eu-central-1"},
                "connection_uris": [{"connection_uri": "postgresql://u:pw@h/neondb"}],
            },
        )

    got = _backend(handler).provision("globex-test")
    assert sent == {
        "project": {"name": "edaip-globex-test", "region_id": "aws-eu-central-1", "pg_version": 17}
    }
    assert got.created and got.neon_project_id == "p-9"
