"""Control-plane database: create it if missing, migrate it, sync the config seeds.

Run ``python -m app.core.control_db`` (the API container does this before starting). Idempotent.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config_store import DEFAULTS_DIR, load_seed, sync_defaults
from app.core.settings import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def ensure_database(url: str) -> bool:
    """Create the database named in ``url`` on its server if it does not exist. True if created."""
    parsed = make_url(url)
    name = parsed.database
    if not name:
        raise ValueError("control database URL has no database name")
    admin = create_engine(parsed.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name}).first()
            if exists:
                return False
            ident = conn.dialect.identifier_preparer.quote(name)
            conn.execute(text(f"CREATE DATABASE {ident}"))
            return True
    finally:
        admin.dispose()


def migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"), ini_section="control")
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic_control"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")


def init_control_plane(url: str | None = None, seeds: Path = DEFAULTS_DIR) -> list[str]:
    """Create, migrate and seed the control plane. Returns the config keys that changed."""
    url = url or get_settings().control_database_url.get_secret_value()
    ensure_database(url)
    migrate(url)
    engine = create_engine(url)
    try:
        with Session(engine) as session, session.begin():
            return sync_defaults(session, load_seed(seeds))
    finally:
        engine.dispose()


@lru_cache
def get_control_engine() -> Engine:
    return create_engine(get_settings().control_database_url.get_secret_value(), pool_pre_ping=True)


@lru_cache
def get_control_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_control_engine(), expire_on_commit=False)


if __name__ == "__main__":
    changed = init_control_plane()
    print(f"control plane ready; {len(changed)} config default(s) inserted or updated")
