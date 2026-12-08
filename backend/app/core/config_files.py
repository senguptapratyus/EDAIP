"""Load and validate the platform configuration. Invalid config fails fast at startup.

Gates and the LLM come from ``configs/gates.yaml`` and ``configs/llm.yaml``. Every number (thresholds,
mapping settings) comes from the config registry seeds in ``configs/defaults/`` (see
``app.core.config_store``); the models below have no numeric defaults of their own.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.config_store import DEFAULTS_DIR, Lookup, SeedLookup
from app.core.settings import get_settings


class MappingThresholds(BaseModel):
    auto_approve: float = Field(ge=0, lt=1)


class OcrThresholds(BaseModel):
    auto_approve: float = Field(ge=0, lt=1)


class ReviewSettings(BaseModel):
    high_risk_reason_min_chars: int = Field(ge=1, le=500)
    max_affected_rows_in_item: int = Field(ge=1, le=10_000)
    never_auto_approve: tuple[str, ...]


class Thresholds(BaseModel):
    mapping: MappingThresholds
    ocr: OcrThresholds
    review: ReviewSettings

    @classmethod
    def from_lookup(cls, get: Lookup) -> Thresholds:
        return cls.model_validate(
            {
                "mapping": {"auto_approve": get("mapping.auto_approve")},
                "ocr": {"auto_approve": get("ocr.auto_approve")},
                "review": {
                    "high_risk_reason_min_chars": get("review.high_risk_reason_min_chars"),
                    "max_affected_rows_in_item": get("review.max_affected_rows_in_item"),
                    "never_auto_approve": tuple(get("review.never_auto_approve")),
                },
            }
        )


class Gate(BaseModel):
    id: str = Field(pattern=r"^G([1-9]|10)$")
    name: str
    stage: str
    description: str


class Gates(BaseModel):
    gates: list[Gate]

    @field_validator("gates")
    @classmethod
    def _unique(cls, gates: list[Gate]) -> list[Gate]:
        ids = [g.id for g in gates]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate gate id")
        return gates


class LlmConfig(BaseModel):
    enabled: bool = True
    provider: Literal["openai_compatible"] = "openai_compatible"
    base_url: str
    model: str
    api_key_env: str = "GROQ_API_KEY"
    temperature: float = Field(0.1, ge=0, le=2)
    timeout_seconds: int = Field(45, ge=1, le=600)
    send_sample_values: bool = True
    max_sample_values: int = Field(6, ge=0, le=50)

    @property
    def api_key_present(self) -> bool:
        return bool(os.environ.get(self.api_key_env, "").strip())

    @property
    def active(self) -> bool:
        return self.enabled and self.api_key_present


class MappingWeights(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ml: float = Field(ge=0)
    name: float = Field(ge=0)
    table: float = Field(ge=0)

    @model_validator(mode="after")
    def _positive_total(self) -> MappingWeights:
        if self.ml + self.name + self.table <= 0:
            raise ValueError("mapping weights must not all be zero")
        return self


class MappingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    top_k: int = Field(ge=1, le=100)
    weights: MappingWeights
    name_only_cap: float = Field(ge=0, le=1)
    max_rows: int = Field(ge=1)
    alternates: int = Field(ge=0, le=20)

    @classmethod
    def from_lookup(cls, get: Lookup) -> MappingConfig:
        return cls.model_validate(
            {
                "top_k": get("mapping.v1.top_k"),
                "weights": get("mapping.v1.weights"),
                "name_only_cap": get("mapping.v1.name_only_cap"),
                "max_rows": get("mapping.max_rows"),
                "alternates": get("mapping.alternates"),
            }
        )


class PlatformConfig(BaseModel):
    thresholds: Thresholds
    gates: Gates
    llm: LlmConfig
    mapping: MappingConfig


def _read(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must contain a mapping at the top level")
    return data


def load_config(config_dir: Path, lookup: Lookup | None = None) -> PlatformConfig:
    """Platform-level config. ``lookup`` defaults to the registry seeds in ``config_dir/defaults``;
    per-client values come from ``ConfigStore.lookup(client_id)``."""
    get = lookup or SeedLookup(directory=config_dir / DEFAULTS_DIR.name)
    return PlatformConfig(
        thresholds=Thresholds.from_lookup(get),
        gates=Gates.model_validate(_read(config_dir / "gates.yaml")),
        llm=LlmConfig.model_validate(_read(config_dir / "llm.yaml")),
        mapping=MappingConfig.from_lookup(get),
    )


@lru_cache
def get_config() -> PlatformConfig:
    return load_config(get_settings().config_dir)
