"""Every tuning value the data-quality code uses, in one object that the caller must supply.

Nothing here has a default. The platform builds a ``DQSettings`` from its config tables (per client;
seed values and their sources are in ``configs/defaults/quality.yaml``) and installs it for the
duration of a call with :func:`use`. Code that needs a value calls :func:`active`; if no settings
are installed it raises instead of falling back to a built-in number. That is what keeps the copied
DQ_Validator code free of hardcoded thresholds (see docs/DQ_IMAP_PLAN.md, section 3.1).
"""

from __future__ import annotations

import contextvars
import re
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, fields
from functools import cached_property
from typing import Any

# Severity labels the assessment can assign. Their weights live in config (quality.severity_weights).
SEVERITIES = ("critical", "high", "medium", "low")


class SettingsNotInstalledError(RuntimeError):
    """Raised when DQ code runs without settings. There is deliberately no fallback."""


@dataclass(frozen=True)
class DQSettings:
    # Vocabularies (audit class V)
    null_tokens: frozenset[str]
    true_tokens: frozenset[str]
    false_tokens: frozenset[str]
    text_bool_tokens: frozenset[str]
    currency_symbols: str
    punctuation_map: tuple[tuple[str, str], ...]
    rule_phrases: tuple[tuple[str, tuple[str, ...]], ...]
    check_phrases: tuple[tuple[str, tuple[str, ...]], ...]
    date_patterns: tuple[tuple[str, str], ...]
    # Type detection (audit class D/O)
    detect_type_share: float
    detect_numeric_share: float
    detect_date_numeric_share: float
    detect_sample_size: int
    detect_seed: int
    detect_precedence: tuple[str, ...]
    phone_min_digits: int
    phone_max_digits: int
    phone_formatted_share: float
    category_min_values: int
    category_max_distinct: int
    category_max_distinct_share: float
    # Output conventions
    date_output_format: str
    date_output_format_with_time: str
    number_max_decimals: int
    round_default_places: int
    # Assessment
    severity_by_issue: tuple[tuple[str, str], ...]
    missing_high_share: float
    uniqueness_min_rows: int
    near_unique_ratio: float
    report_column_issue_null_pct: float
    # LLM-assisted rules (only used when an LLM is configured)
    llm_fallback_failure_share: float
    llm_batch_size: int
    llm_sample_values: int
    # Quality score (plan section 3.2)
    severity_weights: tuple[tuple[str, float], ...]
    dimension_weights: tuple[tuple[str, float], ...]
    # Inferred rule candidates (plan section 3.3)
    infer_min_rows: int
    infer_not_null_max_null_rate: float
    infer_range_quantiles: tuple[float, float]
    infer_pattern_min_share: float
    infer_failure_samples: int

    # ------------------------------------------------------------------ derived, cached
    @cached_property
    def numeric_re(self) -> re.Pattern[str]:
        cur = re.escape(self.currency_symbols)
        return re.compile(rf"^\(?[-+]?[{cur}]?\s*[-+]?(\d{{1,3}}(,\d{{3}})+|\d+)(\.\d+)?\s*%?\)?$")

    @cached_property
    def number_strip_re(self) -> re.Pattern[str]:
        return re.compile(rf"[(){re.escape(self.currency_symbols)},%\s]")

    @cached_property
    def punct_table(self) -> dict[int, str]:
        return str.maketrans(dict(self.punctuation_map))

    def severity_weight(self, severity: str) -> float:
        weights = {k.lower(): v for k, v in self.severity_weights}
        if severity.lower() not in weights:
            raise KeyError(f"quality.severity_weights has no weight for severity {severity!r}")
        return weights[severity.lower()]

    def severity(self, issue: str) -> str:
        mapping = dict(self.severity_by_issue)
        if issue not in mapping:
            raise KeyError(f"quality.severity.by_issue has no severity for issue {issue!r}")
        return mapping[issue]

    def phrases(self, action: str) -> tuple[str, ...]:
        for name, words in (*self.rule_phrases, *self.check_phrases):
            if name == action:
                return words
        raise KeyError(f"no phrase list for {action!r}")

    @classmethod
    def from_lookup(cls, get: Callable[[str], Any]) -> DQSettings:
        """Build from a config lookup (``get("quality.detect.type_share")``). Every key must exist."""
        values: dict[str, Any] = {}
        for f in fields(cls):
            raw = get(CONFIG_KEYS[f.name])
            values[f.name] = _convert(f.name, raw)
        return cls(**values)

    @classmethod
    def from_flat(cls, flat: Mapping[str, Any]) -> DQSettings:
        def get(key: str) -> Any:
            if key not in flat:
                raise KeyError(f"config key {key!r} is missing")
            return flat[key]

        return cls.from_lookup(get)


# Field -> config key. The key names are the contract with configs/defaults/quality.yaml.
CONFIG_KEYS: dict[str, str] = {
    "null_tokens": "quality.vocab.null_tokens",
    "true_tokens": "quality.vocab.true_tokens",
    "false_tokens": "quality.vocab.false_tokens",
    "text_bool_tokens": "quality.vocab.text_bool_tokens",
    "currency_symbols": "quality.vocab.currency_symbols",
    "punctuation_map": "quality.vocab.punctuation_map",
    "rule_phrases": "quality.vocab.rule_phrases",
    "check_phrases": "quality.vocab.check_phrases",
    "date_patterns": "quality.vocab.date_patterns",
    "detect_type_share": "quality.detect.type_share",
    "detect_numeric_share": "quality.detect.numeric_share",
    "detect_date_numeric_share": "quality.detect.date_numeric_share",
    "detect_sample_size": "quality.detect.sample_size",
    "detect_seed": "quality.detect.seed",
    "detect_precedence": "quality.detect.precedence",
    "phone_min_digits": "quality.phone.min_digits",
    "phone_max_digits": "quality.phone.max_digits",
    "phone_formatted_share": "quality.phone.formatted_share",
    "category_min_values": "quality.category.min_values",
    "category_max_distinct": "quality.category.max_distinct",
    "category_max_distinct_share": "quality.category.max_distinct_share",
    "date_output_format": "quality.dates.output_format",
    "date_output_format_with_time": "quality.dates.output_format_with_time",
    "number_max_decimals": "quality.numbers.max_decimals",
    "round_default_places": "quality.numbers.round_default_places",
    "severity_by_issue": "quality.severity.by_issue",
    "missing_high_share": "quality.severity.missing_high_share",
    "uniqueness_min_rows": "quality.uniqueness.min_rows",
    "near_unique_ratio": "quality.uniqueness.near_unique_ratio",
    "report_column_issue_null_pct": "quality.report.column_issue_null_pct",
    "llm_fallback_failure_share": "quality.llm.fallback_failure_share",
    "llm_batch_size": "quality.llm.batch_size",
    "llm_sample_values": "quality.llm.sample_values",
    "severity_weights": "quality.severity_weights",
    "dimension_weights": "quality.dimension_weights",
    "infer_min_rows": "quality.infer.min_rows",
    "infer_not_null_max_null_rate": "quality.infer.not_null_max_null_rate",
    "infer_range_quantiles": "quality.infer.range_quantiles",
    "infer_pattern_min_share": "quality.infer.pattern_min_share",
    "infer_failure_samples": "quality.infer.failure_samples",
}


def _pairs(raw: Any) -> tuple[tuple[str, Any], ...]:
    """Ordered [name, value] pairs. Lists keep order in JSONB; objects would not."""
    out = []
    for item in raw:
        name, value = item
        out.append((str(name), tuple(value) if isinstance(value, list) else value))
    return tuple(out)


def _weights(name: str, raw: Any) -> tuple[tuple[str, float], ...]:
    if not isinstance(raw, Mapping) or not raw:
        raise TypeError(f"{CONFIG_KEYS[name]} must be a non-empty mapping of name -> weight")
    out = tuple((str(k), float(v)) for k, v in raw.items())
    if any(w <= 0 for _, w in out):
        raise ValueError(f"{CONFIG_KEYS[name]}: every weight must be > 0")
    return out


def _convert(name: str, raw: Any) -> Any:
    if name in ("severity_weights", "dimension_weights"):
        return _weights(name, raw)
    if name == "infer_range_quantiles":
        lo, hi = (float(v) for v in raw)
        if not 0 <= lo < hi <= 1:
            raise ValueError("quality.infer.range_quantiles must be [low, high] with 0 <= low < high <= 1")
        return (lo, hi)
    if name in ("null_tokens", "true_tokens", "false_tokens", "text_bool_tokens"):
        return frozenset(str(v) for v in raw)
    if name in ("punctuation_map", "date_patterns", "severity_by_issue"):
        return tuple((str(a), str(b)) for a, b in raw)
    if name in ("rule_phrases", "check_phrases"):
        return tuple((str(a), tuple(str(w) for w in b)) for a, b in _pairs(raw))
    if name == "detect_precedence":
        return tuple(str(v) for v in raw)
    if name in (
        "detect_sample_size",
        "detect_seed",
        "phone_min_digits",
        "phone_max_digits",
        "category_min_values",
        "category_max_distinct",
        "number_max_decimals",
        "round_default_places",
        "uniqueness_min_rows",
        "llm_batch_size",
        "infer_min_rows",
        "infer_failure_samples",
        "llm_sample_values",
    ):
        if isinstance(raw, bool) or int(raw) != raw:
            raise TypeError(f"{CONFIG_KEYS[name]} must be an integer")
        return int(raw)
    if name in ("currency_symbols", "date_output_format", "date_output_format_with_time"):
        return str(raw)
    return float(raw)


_ACTIVE: contextvars.ContextVar[DQSettings | None] = contextvars.ContextVar("edaip_dq_settings", default=None)


def active() -> DQSettings:
    s = _ACTIVE.get()
    if s is None:
        raise SettingsNotInstalledError(
            "edaip_dq was called without settings; pass settings= to assess()/propose_cleaning() "
            "or wrap the call in edaip_dq.settings.use(...)"
        )
    return s


@contextmanager
def use(settings: DQSettings) -> Iterator[DQSettings]:
    token = _ACTIVE.set(settings)
    try:
        yield settings
    finally:
        _ACTIVE.reset(token)
