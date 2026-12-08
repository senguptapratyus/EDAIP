"""Rebuild the mapping prior (model version 0) from the synthetic corpus and store it as JSON.

    uv run python scripts/train_mapping_prior.py

Uses the seed config values (configs/defaults). Deterministic: rerunning gives the same file.
"""

from __future__ import annotations

import time

from app.core.config_store import SeedLookup
from app.services.mapping_prior import build_prior
from edaip_mapping.model import dumps
from edaip_mapping.prior import PRIOR_PATH


def main() -> None:
    start = time.perf_counter()
    model = build_prior(SeedLookup())
    PRIOR_PATH.write_text(dumps(model), encoding="utf-8", newline="\n")
    hold = model.metrics.get("holdout", {})
    print(
        f"wrote {PRIOR_PATH.name}: {model.training_snapshot['rows']} rows, "
        f"holdout log loss {hold.get('log_loss'):.4f}, ECE {hold.get('ece'):.4f}, "
        f"AUC {hold.get('roc_auc'):.4f} "
        f"({time.perf_counter() - start:.0f}s)"
    )


if __name__ == "__main__":
    main()
