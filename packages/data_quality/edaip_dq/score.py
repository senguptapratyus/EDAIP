"""Quality score (docs/DQ_IMAP_PLAN.md section 3.2). Deterministic, no LLM.

For each dimension d, over every check that ran (``report["checks"]``, including checks that
found nothing), with n_c values checked and a_c failures at severity s_c:

    score_d = 100 * (1 - sum(w(s_c) * a_c) / (w_max * sum(n_c)))

``w`` is the client's severity weights and ``w_max`` the largest of them. The overall score is the
weighted mean of the dimension scores, weights from ``quality.dimension_weights``, over the
dimensions that have at least one value checked. All weights come from settings, none from code.
"""

from __future__ import annotations

from typing import Any

from .settings import DQSettings

# Scores are percentages.
FULL_SCORE = 100.0


def quality_score(report: dict[str, Any], settings: DQSettings) -> dict[str, Any]:
    checks = report.get("checks")
    if checks is None:
        raise ValueError("report has no 'checks'; it must come from edaip_dq.assess()")
    w_max = max(w for _, w in settings.severity_weights)
    dim_weights = dict(settings.dimension_weights)

    per_dim: dict[str, dict[str, float]] = {}
    for c in checks:
        d = per_dim.setdefault(
            c["dimension"], {"checks": 0, "checked": 0, "failed": 0, "weighted_failed": 0.0}
        )
        d["checks"] += 1
        d["checked"] += int(c["checked"])
        d["failed"] += int(c["failed"])
        d["weighted_failed"] += settings.severity_weight(str(c["severity"])) * int(c["failed"])

    dimensions: dict[str, dict[str, Any]] = {}
    total_w = weighted = 0.0
    for name, d in sorted(per_dim.items()):
        if d["checked"] <= 0:
            continue
        if name not in dim_weights:
            raise KeyError(f"quality.dimension_weights has no weight for dimension {name!r}")
        score = FULL_SCORE * (1 - d["weighted_failed"] / (w_max * d["checked"]))
        score = max(0.0, min(FULL_SCORE, score))
        dimensions[name] = {**d, "score": round(score, 4), "weight": dim_weights[name]}
        total_w += dim_weights[name]
        weighted += dim_weights[name] * score
    overall = round(weighted / total_w, 4) if total_w else None
    return {
        "overall": overall,
        "dimensions": dimensions,
        "severity_weights": dict(settings.severity_weights),
        "dimension_weights": dim_weights,
    }
