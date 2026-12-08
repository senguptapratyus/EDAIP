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
    """One review gate, as defined in the plan (docs/EDAIP_v2_Project_Plan.md section 7)."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^G([1-9]|10)$")
    name: str
    stage: str
    description: str
    # never: only a person decides. rule: a fixed rule may approve. n/a: nothing is approved here.
    auto_approve: Literal["never", "rule", "n/a"] = "never"
    auto_approved_when: str | None = None
    needs_person: str = "Always."

    @model_validator(mode="after")
    def _rule_needs_condition(self) -> Gate:
        if (self.auto_approve == "rule") != (self.auto_approved_when is not None):
            raise ValueError(f"{self.id}: auto_approved_when goes with auto_approve: rule, and only with it")
        return self


class Gates(BaseModel):
    gates: list[Gate]

    @field_validator("gates")
    @classmethod
    def _unique(cls, gates: list[Gate]) -> list[Gate]:
        ids = [g.id for g in gates]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate gate id")
        missing = {f"G{n}" for n in range(1, 11)} - set(ids)
        if missing:
            raise ValueError(f"missing gates: {', '.join(sorted(missing, key=lambda g: int(g[1:])))}")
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


class MappingConfig(BaseModel):
    """Platform-level mapping settings shown in the API. Scoring settings are built per client
    with ``edaip_mapping.scoring.MappingSettings.from_lookup``."""

    model_config = ConfigDict(extra="forbid")
    max_rows: int = Field(ge=1)
    alternates: int = Field(ge=0, le=20)
    confidence_ceiling: float = Field(gt=0, lt=1)
    min_margin: float = Field(ge=0, le=1)

    @classmethod
    def from_lookup(cls, get: Lookup) -> MappingConfig:
        return cls.model_validate(
            {
                "max_rows": get("mapping.max_rows"),
                "alternates": get("mapping.alternates"),
                "confidence_ceiling": get("mapping.confidence_ceiling"),
                "min_margin": get("mapping.min_margin"),
            }
        )


SourceType = Literal["upload", "db", "portal", "api", "wikipedia", "wikidata", "web_page"]


class ConnectorInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    name: str
    type: SourceType
    implemented: bool
    base_url: str = Field(pattern=r"^https://")
    licence: str
    terms_url: str = Field(pattern=r"^https://")
    terms_note: str
    # False when the source's terms forbid automated collection: it is never proposed or fetched.
    collection_allowed: bool


class FetchSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_agent: str = Field(min_length=5)
    timeout_seconds: float = Field(gt=0, le=120)
    max_response_bytes: int = Field(gt=0)
    min_seconds_between_requests: float = Field(ge=0.1)
    robots_cache_seconds: int = Field(ge=0)


class UploadSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_file_bytes: int = Field(gt=0)


class CollectionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    connectors: list[ConnectorInfo]
    default_source_types: list[SourceType] = Field(min_length=1)
    fetch: FetchSettings
    upload: UploadSettings

    @field_validator("connectors")
    @classmethod
    def _unique_ids(cls, connectors: list[ConnectorInfo]) -> list[ConnectorInfo]:
        ids = [c.id for c in connectors]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate connector id")
        return connectors

    def usable(self) -> list[ConnectorInfo]:
        """Connectors the planner may propose: implemented and allowed by their terms."""
        return [c for c in self.connectors if c.implemented and c.collection_allowed]

    def get(self, connector_id: str) -> ConnectorInfo | None:
        return next((c for c in self.connectors if c.id == connector_id), None)


class PlatformConfig(BaseModel):
    thresholds: Thresholds
    gates: Gates
    llm: LlmConfig
    mapping: MappingConfig
    collection: CollectionConfig

    def gate(self, gate_id: str) -> Gate | None:
        return next((g for g in self.gates.gates if g.id == gate_id), None)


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
        collection=CollectionConfig.model_validate(_read(config_dir / "collection.yaml")),
    )


@lru_cache
def get_config() -> PlatformConfig:
    return load_config(get_settings().config_dir)
