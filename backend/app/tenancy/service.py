"""Provision clients and open their databases (docs/DQ_IMAP_PLAN.md sections 4.1-4.3).

* :func:`provision` looks the client up in the control plane and reuses it; otherwise it asks the
  backend for a database (local) or project (neon), stores the connection URI Fernet-encrypted,
  audits the action in the control plane (without the URI), and creates ``governance``.
* :func:`ensure_schema` creates a phase schema on first use and records it in ``tenant_schema``
  exactly once (the source of docs/NEON_SCHEMA_MAP.md).
* :func:`start_run` makes the ``run_id`` that every row of every phase carries.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core import security
from app.core.config_store import Lookup
from app.models.control import Tenant, TenantSchema, TenantSecret
from app.services import audit
from app.tenancy.backends import Backend, LocalBackend, NeonBackend, Provisioned, TenancyConfigError
from app.tenancy.schemas import GOVERNANCE, create_governance, create_phase, existing_schemas


@dataclass(frozen=True)
class TenantHandle:
    client_id: uuid.UUID
    slug: str
    backend: str
    engine: Engine

    def session(self) -> Session:
        """ORM session whose unqualified tables (review_item, audit_event ...) are governance.*"""
        return sessionmaker(bind=self.engine, expire_on_commit=False)()


def backend_for(get: Lookup, *, admin_url: str, name: str | None = None) -> Backend:
    which = name or str(get("tenancy.backend"))
    if which == "local":
        return LocalBackend(admin_url, str(get("tenancy.local.database_prefix")))
    if which == "neon":
        return NeonBackend(
            api_base=str(get("tenancy.neon.api_base")),
            region=str(get("tenancy.neon.region")),
            pg_version=int(get("tenancy.neon.pg_version")),
            max_projects=int(get("tenancy.neon.max_projects")),
        )
    raise TenancyConfigError(f"unknown tenancy backend {which!r}")


@lru_cache(maxsize=64)
def _engine(uri: str) -> Engine:
    engine = create_engine(uri, pool_pre_ping=True, connect_args={"connect_timeout": 10})

    @event.listens_for(engine, "connect")
    def _search_path(dbapi_conn: Any, _record: Any) -> None:
        cur = dbapi_conn.cursor()
        cur.execute(f"SET search_path TO {GOVERNANCE}, public")
        cur.close()
        dbapi_conn.commit()

    return engine


def handle(control: Session, client_id: uuid.UUID) -> TenantHandle:
    tenant = control.get(Tenant, client_id)
    secret = control.get(TenantSecret, client_id)
    if tenant is None or secret is None:
        raise TenancyConfigError(f"client {client_id} is not provisioned")
    return TenantHandle(
        tenant.client_id,
        tenant.slug,
        tenant.backend,
        _engine(security.decrypt(secret.connection_uri_encrypted)),
    )


def provision(
    control: Session, slug: str, display_name: str, backend: Backend, *, actor: str = "system:tenancy"
) -> TenantHandle:
    tenant = control.scalars(select(Tenant).where(Tenant.slug == slug)).one_or_none()
    if tenant is None:
        got: Provisioned = backend.provision(slug)
        tenant = Tenant(
            slug=slug,
            display_name=display_name,
            backend=backend.name,
            neon_project_id=got.neon_project_id,
            region=got.region,
            database_name=got.database_name,
            status="ready",
        )
        control.add(tenant)
        control.flush()
        control.add(
            TenantSecret(
                client_id=tenant.client_id, connection_uri_encrypted=security.encrypt(got.connection_uri)
            )
        )
        control.flush()
        audit.append(
            control,
            actor=actor,
            action="tenant.provisioned",
            entity_type="tenant",
            entity_id=str(tenant.client_id),
            details={
                "slug": slug,
                "backend": backend.name,
                "database": got.database_name,
                "neon_project_id": got.neon_project_id,
                "region": got.region,
                "created": got.created,
            },
        )
    h = handle(control, tenant.client_id)
    with h.engine.begin() as conn:
        create_governance(conn)
    _record_schema(control, h, GOVERNANCE, None)
    return h


def _record_schema(control: Session, h: TenantHandle, schema: str, run_id: uuid.UUID | None) -> bool:
    if control.get(TenantSchema, (h.client_id, schema)) is not None:
        return False
    seq = (
        control.scalar(select(func.max(TenantSchema.seq)).where(TenantSchema.client_id == h.client_id)) or 0
    ) + 1
    control.add(TenantSchema(client_id=h.client_id, schema_name=schema, seq=seq, created_by_run_id=run_id))
    control.flush()
    audit.append(
        control,
        actor="system:tenancy",
        action="tenant.schema_created",
        entity_type="tenant",
        entity_id=str(h.client_id),
        details={"schema": schema, "seq": seq, "run_id": str(run_id) if run_id else None},
    )
    return True


def ensure_schema(control: Session, h: TenantHandle, phase: str, run_id: uuid.UUID) -> bool:
    """Create the phase schema if this client has never reached the phase. Idempotent.
    Returns True the first time only."""
    with h.engine.begin() as conn:
        create_phase(conn, phase)
    return _record_schema(control, h, phase, run_id)


def schemas(h: TenantHandle) -> set[str]:
    with h.engine.connect() as conn:
        return existing_schemas(conn)


def start_run(h: TenantHandle, source_name: str) -> uuid.UUID:
    run_id = uuid.uuid4()
    with h.engine.begin() as conn:
        conn.execute(
            text("INSERT INTO governance.run (run_id, client_id, source_name) VALUES (:r, :c, :s)"),
            {"r": run_id, "c": h.client_id, "s": source_name},
        )
    return run_id


def register_table(
    conn: Any,
    *,
    schema: str,
    table: str,
    layer: str,
    run_id: uuid.UUID,
    columns: Iterable[str],
    source_name: str | None = None,
) -> None:
    conn.execute(
        text(
            "INSERT INTO governance.catalog (schema_name, table_name, source_name, layer, run_id, columns) "
            "VALUES (:s, :t, :src, :l, :r, CAST(:c AS jsonb)) "
            "ON CONFLICT (schema_name, table_name) DO NOTHING"
        ),
        {
            "s": schema,
            "t": table,
            "src": source_name,
            "l": layer,
            "r": run_id,
            "c": json.dumps(list(columns)),
        },
    )


def drop(control: Session, h: TenantHandle, backend: Backend) -> None:
    """Remove a client's database (local backend; used by tests) and its control-plane rows."""
    tenant = control.get(Tenant, h.client_id)
    if tenant is None:
        return
    h.engine.dispose()
    backend.drop(Provisioned(database_name=tenant.database_name, connection_uri=""))
    from sqlalchemy import delete

    from app.models.control import ClientConfig

    for model in (TenantSchema, TenantSecret, ClientConfig):
        control.execute(delete(model).where(model.client_id == h.client_id))
    control.delete(tenant)
    control.flush()
