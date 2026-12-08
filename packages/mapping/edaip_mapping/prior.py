"""The bundled prior model (version 0), stored as JSON. See backend/app/services/mapping_prior.py."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .model import LogisticModel

PRIOR_PATH = Path(__file__).resolve().parent / "models" / "prior_v0.json"


@lru_cache
def load_prior(path: Path = PRIOR_PATH) -> LogisticModel:
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run scripts/train_mapping_prior.py")
    return LogisticModel.from_dict(json.loads(path.read_text(encoding="utf-8")))
