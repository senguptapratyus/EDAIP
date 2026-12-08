"""Configuration registry: platform defaults plus per-client overrides, in the control plane.

* Seeds live in ``configs/defaults/*.yaml``; every entry has a value, a reason and a source (where
  the number came from). ``sync_defaults`` copies them into ``config_default`` (run by the control
  migration and by ``scripts/sync_config_defaults.py``). At runtime only the tables are read.
* ``ConfigStore.get(key, client_id)`` returns the client's override if there is one, else the
  default. A missing key raises; there is never a silent built-in fallback.
* Overrides are validated (type, bounds, override policy) and every change is audited.
* ``SeedLookup`` reads the seed files directly. It exists for unit and characterisation tests,
  which must not need a database; production code paths take a lookup and never read YAML.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import REPO_ROOT

DEFAULTS_DIR = REPO_ROOT / "configs" / "defaults"
OVERRIDE_POLICIES = ("any", "lower_only", "none")

Lookup = Callable[[str], Any]


class ConfigError(ValueError):
    """Invalid configuration value or missing key."""


class MissingConfigError(ConfigError, KeyError):
    pass


@dataclass(frozen=True)
class SeedEntry:
    key: str
    value: Any
    reason: str
    source: str
    min_value: float | None = None
    max_value: float | None = None
    exclusive_max: float | None = None
    client_override: str = "any"


def load_seed(directory: Path = DEFAULTS_DIR) -> dict[str, SeedEntry]:
    """Read and validate every seed file. Duplicate keys across files are an error."""
    entries: dict[str, SeedEntry] = {}
    files = sorted(directory.glob("*.yaml"))
    if not files:
        raise ConfigError(f"no seed files in {directory}")
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ConfigError(f"{path.name} must be a mapping of key -> entry")
        for key, raw in data.items():
            if key in entries:
                raise ConfigError(f"config key {key!r} is defined twice")
            if not isinstance(raw, dict) or "value" not in raw:
                raise ConfigError(f"{path.name}: {key} needs at least 'value', 'reason' and 'source'")
            for required in ("reason", "source"):
                if not str(raw.get(required, "")).strip():
                    raise ConfigError(f"{path.name}: {key} has no {required}")
            entry = SeedEntry(
                key=str(key),
                value=raw["value"],
                reason=str(raw["reason"]).strip(),
                source=str(raw["source"]).strip(),
                min_value=raw.get("min"),
                max_value=raw.get("max"),
                exclusive_max=raw.get("exclusive_max"),
                client_override=str(raw.get("client_override", "any")),
            )
            validate_value(entry, entry.value)
            entries[entry.key] = entry
    return entries


def _is_number(v: Any) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool)


def validate_value(entry: SeedEntry, value: Any) -> None:
    """Type must match the seed's; numbers must respect min/max/exclusive_max."""
    if entry.client_override not in OVERRIDE_POLICIES:
        raise ConfigError(f"{entry.key}: client_override must be one of {OVERRIDE_POLICIES}")
    seed = entry.value
    if _is_number(seed):
        if not _is_number(value) or not math.isfinite(float(value)):
            raise ConfigError(f"{entry.key} must be a finite number")
        if isinstance(seed, int) and not isinstance(seed, bool) and float(value) != int(value):
            raise ConfigError(f"{entry.key} must be a whole number")
        if entry.min_value is not None and value < entry.min_value:
            raise ConfigError(f"{entry.key} must be >= {entry.min_value}")
        if entry.max_value is not None and value > entry.max_value:
            raise ConfigError(f"{entry.key} must be <= {entry.max_value}")
        if entry.exclusive_max is not None and value >= entry.exclusive_max:
            raise ConfigError(f"{entry.key} must be < {entry.exclusive_max}")
    elif isinstance(seed, bool):
        if not isinstance(value, bool):
            raise ConfigError(f"{entry.key} must be true or false")
    elif isinstance(seed, str):
        if not isinstance(value, str):
            raise ConfigError(f"{entry.key} must be text")
    elif isinstance(seed, list):
        if not isinstance(value, list):
            raise ConfigError(f"{entry.key} must be a list")
    elif isinstance(seed, dict):
        if not isinstance(value, dict):
            raise ConfigError(f"{entry.key} must be a mapping")
    if entry.key.endswith("confidence_ceiling") and not (0 < float(value) < 1):
        raise ConfigError(f"{entry.key} must be strictly between 0 and 1")


class SeedLookup:
    """Lookup over the seed files, with optional overrides. Tests only (no database)."""

    def __init__(self, overrides: Mapping[str, Any] | None = None, directory: Path = DEFAULTS_DIR):
        self.entries = load_seed(directory)
        self.overrides = dict(overrides or {})
        for key, value in self.overrides.items():
            if key not in self.entries:
                raise MissingConfigError(f"unknown config key {key!r}")
            validate_value(self.entries[key], value)

    def __call__(self, key: str) -> Any:
        if key in self.overrides:
            return self.overrides[key]
        if key not in self.entries:
            raise MissingConfigError(f"config key {key!r} is not defined")
        return self.entries[key].value

    def flat(self) -> dict[str, Any]:
        return {k: self(k) for k in self.entries}


# ----------------------------------------------------------------------------- database-backed


def sync_defaults(
    session: Session, entries: Mapping[str, SeedEntry], actor: str = "system:seed"
) -> list[str]:
    """Insert missing defaults and update changed ones (version + 1). Returns the keys touched.
    Each change is audited in the control plane. Keys no longer in the seed are left in place."""
    from app.models.control import ConfigDefault
    from app.services import audit

    touched: list[str] = []
    existing = {row.key: row for row in session.scalars(select(ConfigDefault))}
    for key, e in entries.items():
        row = existing.get(key)
        fields = {
            "value": e.value,
            "min_value": e.min_value,
            "max_value": e.max_value,
            "exclusive_max": e.exclusive_max,
            "client_override": e.client_override,
            "reason": e.reason,
            "source": e.source,
        }
        if row is None:
            session.add(ConfigDefault(key=key, version=1, **fields))
            change = {"key": key, "new": e.value, "version": 1}
        elif any(getattr(row, f) != v for f, v in fields.items()):
            old = row.value
            for f, v in fields.items():
                setattr(row, f, v)
            row.version += 1
            change = {"key": key, "old": old, "new": e.value, "version": row.version}
        else:
            continue
        touched.append(key)
        session.flush()
        audit.append(
            session,
            actor=actor,
            action="config.default_set",
            entity_type="config",
            entity_id=key,
            details=change,
        )
    return touched


class ConfigStore:
    """Reads defaults and per-client overrides from the control plane."""

    def __init__(self, session: Session):
        self.session = session

    def _default(self, key: str):
        from app.models.control import ConfigDefault

        row = self.session.get(ConfigDefault, key)
        if row is None:
            raise MissingConfigError(f"config key {key!r} is not defined")
        return row

    def get(self, key: str, client_id: uuid.UUID | None = None) -> Any:
        from app.models.control import ClientConfig

        if client_id is not None:
            override = self.session.get(ClientConfig, (client_id, key))
            if override is not None:
                return override.value
        return self._default(key).value

    def lookup(self, client_id: uuid.UUID | None = None) -> Lookup:
        cache: dict[str, Any] = {}

        def get(key: str) -> Any:
            if key not in cache:
                cache[key] = self.get(key, client_id)
            return cache[key]

        return get

    def set_override(self, client_id: uuid.UUID, key: str, value: Any, *, actor: str, reason: str) -> None:
        from app.models.control import ClientConfig
        from app.services import audit

        if len(reason.strip()) < 3:
            raise ConfigError("a reason is required to change configuration")
        row = self._default(key)
        entry = SeedEntry(
            key=key,
            value=row.value,
            reason=row.reason,
            source=row.source,
            min_value=row.min_value,
            max_value=row.max_value,
            exclusive_max=row.exclusive_max,
            client_override=row.client_override,
        )
        if entry.client_override == "none":
            raise ConfigError(f"{key} cannot be overridden per client")
        validate_value(entry, value)
        if entry.client_override == "lower_only" and value > row.value:
            raise ConfigError(f"{key} can only be lowered per client (platform value {row.value})")
        existing = self.session.get(ClientConfig, (client_id, key))
        old = existing.value if existing is not None else None
        if existing is None:
            self.session.add(
                ClientConfig(client_id=client_id, key=key, value=value, set_by=actor, reason=reason)
            )
        else:
            existing.value, existing.set_by, existing.reason = value, actor, reason
        self.session.flush()
        audit.append(
            self.session,
            actor=actor,
            action="config.client_override_set",
            entity_type="config",
            entity_id=key,
            details={"client_id": str(client_id), "old": old, "new": value, "reason": reason},
        )
