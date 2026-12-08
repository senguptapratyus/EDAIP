"""DDL shared by every database that keeps an audit log (main, control plane, client governance).

``append_only_sql(schema)`` returns the statements that make ``<schema>.audit_event`` append-only:
the database refuses UPDATE, DELETE and TRUNCATE whoever asks. Same function and triggers as
migration 0001, made schema-aware and idempotent so they can run on first use of a schema.
"""

from __future__ import annotations

import re

_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def quote_ident(name: str) -> str:
    """Quote a schema/table name we generated ourselves; anything unexpected is refused."""
    if not _IDENT.match(name):
        raise ValueError(f"unsafe SQL identifier: {name!r}")
    return f'"{name}"'


def append_only_sql(schema: str | None = None) -> list[str]:
    prefix = f"{quote_ident(schema)}." if schema else ""
    table = f"{prefix}audit_event"
    fn = f"{prefix}audit_event_append_only"
    return [
        f"""
        CREATE OR REPLACE FUNCTION {fn}() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_event is append-only: % is not allowed', TG_OP
                USING ERRCODE = 'insufficient_privilege';
        END;
        $$;
        """,
        f"DROP TRIGGER IF EXISTS audit_event_no_update_delete ON {table}",
        f"CREATE TRIGGER audit_event_no_update_delete BEFORE UPDATE OR DELETE ON {table} "
        f"FOR EACH ROW EXECUTE FUNCTION {fn}()",
        f"DROP TRIGGER IF EXISTS audit_event_no_truncate ON {table}",
        f"CREATE TRIGGER audit_event_no_truncate BEFORE TRUNCATE ON {table} "
        f"FOR EACH STATEMENT EXECUTE FUNCTION {fn}()",
    ]


def append_only_table_sql(schema: str, table: str) -> list[str]:
    """Same protection for any table that must never change (Bronze raw tables, mapping feedback)."""
    qualified = f"{quote_ident(schema)}.{quote_ident(table)}"
    fn = f"{quote_ident(schema)}.{quote_ident(table + '_append_only')}"
    return [
        f"""
        CREATE OR REPLACE FUNCTION {fn}() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '{schema}.{table} is append-only: % is not allowed', TG_OP
                USING ERRCODE = 'insufficient_privilege';
        END;
        $$;
        """,
        f"DROP TRIGGER IF EXISTS no_update_delete ON {qualified}",
        f"CREATE TRIGGER no_update_delete BEFORE UPDATE OR DELETE ON {qualified} "
        f"FOR EACH ROW EXECUTE FUNCTION {fn}()",
        f"DROP TRIGGER IF EXISTS no_truncate ON {qualified}",
        f"CREATE TRIGGER no_truncate BEFORE TRUNCATE ON {qualified} "
        f"FOR EACH STATEMENT EXECUTE FUNCTION {fn}()",
    ]
