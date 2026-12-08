from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.core.settings import get_settings
from app.models.control import ControlBase

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

target_metadata = ControlBase.metadata


def run_migrations_online() -> None:
    url = config.attributes.get("database_url") or get_settings().control_database_url.get_secret_value()
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
