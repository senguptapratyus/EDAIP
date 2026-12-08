"""Load and validate the YAML files in configs/. Invalid config fails fast at startup."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.settings import get_settings


class MappingThresholds(BaseModel):
    auto_approve: float = Field(0.90, ge=0, le=1)


class OcrThresholds(BaseModel):
    auto_approve: float = Field(0.80, ge=0, le=1)


class ReviewSettings(BaseModel):
    high_risk_reason_min_chars: int = Field(10, ge=1, le=500)
    max_affected_rows_in_item: int = Field(200, ge=1, le=10_000)


class Thresholds(BaseModel):
    mapping: MappingThresholds = MappingThresholds()
    ocr: OcrThresholds = OcrThresholds()
    review: ReviewSettings = ReviewSettings()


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


def load_config(config_dir: Path) -> PlatformConfig:
    return PlatformConfig(
        thresholds=Thresholds.model_validate(_read(config_dir / "thresholds.yaml")),
        gates=Gates.model_validate(_read(config_dir / "gates.yaml")),
        llm=LlmConfig.model_validate(_read(config_dir / "llm.yaml")),
        mapping=MappingConfig.model_validate(_read(config_dir / "mapping.yaml")),
    )


@lru_cache
def get_config() -> PlatformConfig:
    return load_config(get_settings().config_dir)
