"""Process settings from environment variables (12-factor). Secrets are SecretStr so they never
appear in repr(), logs or error messages."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EDAIP_", extra="ignore")

    env: str = "dev"
    database_url: SecretStr = SecretStr("postgresql+psycopg://edaip:edaip@127.0.0.1:5433/edaip")
    # Control plane: tenant routing, config registry, platform audit. Never client data.
    control_database_url: SecretStr = SecretStr(
        "postgresql+psycopg://edaip:edaip@127.0.0.1:5433/edaip_control"
    )
    redis_url: str = "redis://127.0.0.1:6380/0"

    s3_endpoint: str = "http://127.0.0.1:9000"
    s3_access_key: SecretStr = SecretStr("")
    s3_secret_key: SecretStr = SecretStr("")
    s3_region: str = "us-east-1"
    buckets: tuple[str, ...] = ("bronze", "silver", "exports")

    secret_key: SecretStr = SecretStr("")
    config_dir: Path = Field(default=REPO_ROOT / "configs")
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
