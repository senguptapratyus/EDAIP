"""Where a client's database comes from.

* ``LocalBackend``: one database per client on the platform PostgreSQL (decision D2, dev and CI).
* ``NeonBackend``: one Neon project per client through the Neon API v2. Needs ``NEON_API_KEY``;
  without it every call fails with :class:`TenancyConfigError`, nothing is skipped silently.
  An existing project (found by name) is always reused; the project limit from config is enforced
  before creating one.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.models.ddl import quote_ident

NEON_API_KEY_ENV = "NEON_API_KEY"
HTTP_TIMEOUT_SECONDS = 30.0


class TenancyConfigError(RuntimeError):
    """Tenancy cannot proceed because configuration or credentials are missing or exhausted."""


@dataclass(frozen=True)
class Provisioned:
    database_name: str
    connection_uri: str  # SQLAlchemy URL with credentials: stored encrypted, never logged
    neon_project_id: str | None = None
    region: str | None = None
    created: bool = True


class Backend(Protocol):
    name: str

    def provision(self, slug: str) -> Provisioned: ...

    def drop(self, provisioned: Provisioned) -> None: ...


def _db_ident(prefix: str, slug: str) -> str:
    return f"{prefix}{slug.replace('-', '_')}"


class LocalBackend:
    name = "local"

    def __init__(self, admin_url: str, prefix: str):
        self.admin_url = admin_url
        self.prefix = prefix

    def provision(self, slug: str) -> Provisioned:
        db = _db_ident(self.prefix, slug)
        quote_ident(db)  # refuses anything unexpected
        url = make_url(self.admin_url)
        admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
        try:
            with admin.connect() as conn:
                exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db}).first()
                if not exists:
                    conn.execute(text(f"CREATE DATABASE {quote_ident(db)}"))
        finally:
            admin.dispose()
        uri = url.set(database=db).render_as_string(hide_password=False)
        return Provisioned(database_name=db, connection_uri=uri, created=not exists)

    def drop(self, provisioned: Provisioned) -> None:
        url = make_url(self.admin_url)
        admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
        try:
            with admin.connect() as conn:
                conn.execute(
                    text(f"DROP DATABASE IF EXISTS {quote_ident(provisioned.database_name)} WITH (FORCE)")
                )
        finally:
            admin.dispose()


def _sqlalchemy_uri(neon_uri: str) -> str:
    if neon_uri.startswith("postgresql://"):
        return "postgresql+psycopg://" + neon_uri[len("postgresql://") :]
    if neon_uri.startswith("postgres://"):
        return "postgresql+psycopg://" + neon_uri[len("postgres://") :]
    return neon_uri


class NeonBackend:
    name = "neon"

    def __init__(
        self,
        *,
        api_base: str,
        region: str,
        pg_version: int,
        max_projects: int,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        self.api_base = api_base.rstrip("/")
        self.region = region
        self.pg_version = pg_version
        self.max_projects = max_projects
        self._api_key = api_key if api_key is not None else os.environ.get(NEON_API_KEY_ENV, "")
        self._transport = transport

    def _client(self, slug: str) -> httpx.Client:
        if not self._api_key.strip():
            raise TenancyConfigError(
                f"{NEON_API_KEY_ENV} is not set; cannot create or find a Neon project for client {slug}"
            )
        return httpx.Client(
            base_url=self.api_base,
            headers={"Authorization": f"Bearer {self._api_key}", "Accept": "application/json"},
            timeout=HTTP_TIMEOUT_SECONDS,
            transport=self._transport,
        )

    @staticmethod
    def project_name(slug: str) -> str:
        return f"edaip-{slug}"

    def _projects(self, client: httpx.Client) -> list[dict[str, Any]]:
        r = client.get("/projects", params={"limit": 400})
        r.raise_for_status()
        return list(r.json().get("projects", []))

    def _uri(self, client: httpx.Client, project: dict[str, Any]) -> str:
        r = client.get(
            f"/projects/{project['id']}/connection_uri",
            params={"database_name": "neondb", "role_name": "neondb_owner"},
        )
        r.raise_for_status()
        return str(r.json()["uri"])

    def provision(self, slug: str) -> Provisioned:
        name = self.project_name(slug)
        with self._client(slug) as client:
            projects = self._projects(client)
            existing = next((p for p in projects if p.get("name") == name), None)
            if existing is not None:  # crash recovery and idempotency: never a second project
                return Provisioned(
                    database_name="neondb",
                    connection_uri=_sqlalchemy_uri(self._uri(client, existing)),
                    neon_project_id=str(existing["id"]),
                    region=existing.get("region_id"),
                    created=False,
                )
            if len(projects) >= self.max_projects:
                raise TenancyConfigError(
                    f"Neon project limit reached ({len(projects)} of tenancy.neon.max_projects="
                    f"{self.max_projects}); cannot create a project for client {slug}"
                )
            r = client.post(
                "/projects",
                json={"project": {"name": name, "region_id": self.region, "pg_version": self.pg_version}},
            )
            r.raise_for_status()
            body = r.json()
            uris = body.get("connection_uris") or []
            uri = uris[0]["connection_uri"] if uris else self._uri(client, body["project"])
            return Provisioned(
                database_name="neondb",
                connection_uri=_sqlalchemy_uri(uri),
                neon_project_id=str(body["project"]["id"]),
                region=body["project"].get("region_id", self.region),
                created=True,
            )

    def drop(self, provisioned: Provisioned) -> None:
        raise TenancyConfigError("deleting Neon projects is not automated; delete it in the Neon console")
