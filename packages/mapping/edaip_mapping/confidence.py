"""The confidence ceiling: no confidence the platform produces ever reaches 1.0.

Every mapping confidence (any model, cold start included) and every learned cleaning confidence
passes through :func:`finalise`. The ceiling comes from config (``mapping.confidence_ceiling``,
``quality.cleaning.confidence_ceiling``; seed 0.97, docs/DQ_IMAP_PLAN.md section 2.3). A bad ceiling
is refused before anything is clamped, so a misconfiguration can never let 1.0 through.
"""

from __future__ import annotations

import math


class CeilingError(ValueError):
    """The configured ceiling is not strictly between 0 and 1."""


def check_ceiling(ceiling: float) -> float:
    if isinstance(ceiling, bool) or not isinstance(ceiling, int | float) or not (0.0 < float(ceiling) < 1.0):
        raise CeilingError(f"confidence ceiling must be strictly between 0 and 1, got {ceiling!r}")
    return float(ceiling)


def finalise(p: float, ceiling: float) -> float:
    """Clamp a probability into [0, ceiling]. NaN and infinities are errors, not values."""
    c = check_ceiling(ceiling)
    p = float(p)
    if not math.isfinite(p):
        raise ValueError(f"confidence is not a finite number: {p!r}")
    return min(max(p, 0.0), c)
