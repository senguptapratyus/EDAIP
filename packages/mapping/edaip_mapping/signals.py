"""Pair signals for mapping v2 (docs/DQ_IMAP_PLAN.md section 2.1).

Each signal is one independent piece of evidence in [0, 1]. How much each one counts is learned
(``model.py``); nothing here weighs one signal against another. A new kind of evidence is added
as a new signal, never as a weight. The 1 / 0.5 / 0 levels of ``declared_type_match`` are an
ordinal encoding (same family / compatible / incompatible), not a tuning value.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np

from .profile import ColumnProfile

FEATURES: tuple[str, ...] = (
    "name_levenshtein",
    "name_token_jaccard",
    "name_char_ngram_cosine",
    "name_exact_norm",
    "name_containment",
    "table_name_similarity",
    "declared_type_match",
    "semantic_type_match",
    "value_jaccard",
    "value_containment",
    "cardinality_ratio",
    "null_rate_similarity",
    "numeric_distribution_similarity",
    "length_similarity",
    "shape_similarity",
    "top_values_jaccard",
    "has_data",
)

# Ordinal encoding of the declared-type relation (see module docstring).
SAME_FAMILY, COMPATIBLE_FAMILY, OTHER_FAMILY = 1.0, 0.5, 0.0


@dataclass(frozen=True)
class SignalSettings:
    name_ngram_n: int
    type_families: Mapping[str, Sequence[str]]  # family -> declared type prefixes
    compatible_families: Sequence[Sequence[str]]  # pairs of families that can hold the same data


def _ratio(a: str, b: str) -> float:
    if not a and not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _jaccard(a: frozenset | set, b: frozenset | set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _ngrams(s: str, n: int) -> Counter:
    s = f" {s} "
    return Counter(s[i : i + n] for i in range(max(1, len(s) - n + 1)))


def _cosine(a: Mapping[str, float], b: Mapping[str, float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def _prefix_match(a: str, b: str) -> bool:
    return a == b or (len(a) >= 2 and b.startswith(a)) or (len(b) >= 2 and a.startswith(b))


def _containment(a: tuple[str, ...], b: tuple[str, ...]) -> float:
    """Share of the shorter name's tokens that match a token of the other, allowing abbreviations
    by prefix (cust ~ customer, qty does not match quantity: that one the model learns elsewhere)."""
    if not a or not b:
        return 0.0
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    return sum(any(_prefix_match(t, u) for u in long_) for t in short) / len(short)


def _family(declared: str | None, families: Mapping[str, Sequence[str]]) -> str | None:
    if not declared:
        return None
    up = declared.upper()
    for fam, prefixes in families.items():
        if any(up.startswith(p.upper()) for p in prefixes):
            return fam
    return None


def _ks_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """1 - two-sample Kolmogorov-Smirnov statistic (both arrays sorted)."""
    if len(a) == 0 or len(b) == 0:
        return 0.0
    grid = np.concatenate([a, b])
    cdf_a = np.searchsorted(a, grid, side="right") / len(a)
    cdf_b = np.searchsorted(b, grid, side="right") / len(b)
    return float(1.0 - np.max(np.abs(cdf_a - cdf_b)))


def strip_shared_prefix(names: Sequence[str]) -> dict[str, str]:
    """Remove the leading tokens every table on one side shares (LEG_, LP_, src_ ...)."""
    from .profile import name_tokens

    toks = {n: name_tokens(n) for n in names}
    if len(toks) < 2:
        return {n: "".join(t) for n, t in toks.items()}
    shared = 0
    first = next(iter(toks.values()))
    while all(len(t) > shared + 1 and t[shared] == first[shared] for t in toks.values()):
        shared += 1
    return {n: "".join(t[shared:]) for n, t in toks.items()}


def pair_signals(
    s: ColumnProfile, t: ColumnProfile, table_similarity: float, settings: SignalSettings
) -> dict[str, float]:
    sj, tj = "".join(s.tokens), "".join(t.tokens)
    data = s.has_data and t.has_data
    fam_s = _family(s.declared_type, settings.type_families)
    fam_t = _family(t.declared_type, settings.type_families)
    if fam_s is None or fam_t is None or not data:
        type_match = OTHER_FAMILY
    elif fam_s == fam_t:
        type_match = SAME_FAMILY
    elif any({fam_s, fam_t} == set(p) for p in settings.compatible_families):
        type_match = COMPATIBLE_FAMILY
    else:
        type_match = OTHER_FAMILY
    if data:
        inter = len(s.values & t.values)
        max_len = max(s.mean_length, t.mean_length)
        values = {
            "value_jaccard": _jaccard(s.values, t.values),
            "value_containment": inter / len(s.values) if s.values else 0.0,
            "cardinality_ratio": (
                min(s.distinct_ratio, t.distinct_ratio) / max(s.distinct_ratio, t.distinct_ratio)
                if max(s.distinct_ratio, t.distinct_ratio) > 0
                else 0.0
            ),
            "null_rate_similarity": 1.0 - abs(s.null_rate - t.null_rate),
            "numeric_distribution_similarity": _ks_similarity(s.numeric, t.numeric),
            "length_similarity": 1.0 - abs(s.mean_length - t.mean_length) / max_len if max_len else 0.0,
            "shape_similarity": _cosine(s.shapes, t.shapes),
            "top_values_jaccard": _jaccard(s.top_values, t.top_values),
            "semantic_type_match": float(s.semantic_type is not None and s.semantic_type == t.semantic_type),
        }
    else:
        values = dict.fromkeys(
            (
                "value_jaccard",
                "value_containment",
                "cardinality_ratio",
                "null_rate_similarity",
                "numeric_distribution_similarity",
                "length_similarity",
                "shape_similarity",
                "top_values_jaccard",
                "semantic_type_match",
            ),
            0.0,
        )
    out = {
        "name_levenshtein": _ratio(sj, tj),
        "name_token_jaccard": _jaccard(set(s.tokens), set(t.tokens)),
        "name_char_ngram_cosine": _cosine(
            _ngrams(sj, settings.name_ngram_n), _ngrams(tj, settings.name_ngram_n)
        ),
        "name_exact_norm": float(sj == tj and bool(sj)),
        "name_containment": _containment(s.tokens, t.tokens),
        "table_name_similarity": table_similarity,
        "declared_type_match": type_match,
        "has_data": float(data),
        **values,
    }
    return {k: float(out[k]) for k in FEATURES}
