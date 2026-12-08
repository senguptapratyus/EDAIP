r"""Load the bundled mapping model safely.

Replaces IMAP-clean's ``load_active_model`` / ``training.model_registry``. The registry file is
the original, unchanged; its paths are Windows-style relative paths (``models\x.pkl``), so only
the file name is used, resolved next to the registry. A pickle can run arbitrary code when loaded,
so the file must match the SHA-256 recorded in ``SHA256SUMS`` before it is unpickled.
"""

from __future__ import annotations

import hashlib
import json
import pickle
from functools import lru_cache
from pathlib import Path, PureWindowsPath
from typing import Any

MODEL_DIR = Path(__file__).resolve().parent / "models"


class ModelIntegrityError(RuntimeError):
    """The model file is missing, unknown or does not match its recorded hash."""


def _expected_hashes(model_dir: Path) -> dict[str, str]:
    sums = model_dir / "SHA256SUMS"
    if not sums.exists():
        raise ModelIntegrityError(f"{sums} is missing")
    out: dict[str, str] = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            out[name.strip().lstrip("*")] = digest.lower()
    return out


def active_model_path(model_dir: Path = MODEL_DIR) -> Path:
    registry = json.loads((model_dir / "model_registry.json").read_text(encoding="utf-8"))
    model_id = registry.get("active_model")
    if not model_id:
        raise ModelIntegrityError("the model registry has no ACTIVE model")
    entry = registry["models"][model_id]
    return model_dir / PureWindowsPath(entry["path"]).name


def load_model(model_dir: Path = MODEL_DIR) -> tuple[dict[str, Any], Path]:
    """Return (payload, path) of the ACTIVE model after checking its SHA-256."""
    path = active_model_path(model_dir)
    expected = _expected_hashes(model_dir).get(path.name)
    if expected is None:
        raise ModelIntegrityError(f"{path.name} is not listed in SHA256SUMS")
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ModelIntegrityError(f"{path.name}: SHA-256 {actual[:12]}... does not match {expected[:12]}...")
    payload = pickle.loads(data)  # noqa: S301 - only the bundled file, after the hash check above
    if "model" not in payload or not payload.get("feature_columns"):
        raise ModelIntegrityError(f"{path.name} has no 'model' / 'feature_columns'")
    return payload, path


@lru_cache(maxsize=1)
def default_model() -> dict[str, Any]:
    return load_model()[0]
