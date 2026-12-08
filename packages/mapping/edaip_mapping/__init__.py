"""EDAIP mapping package: column-mapping *proposals* scored by IMAP-clean's model.

The core logic and the model are copied from IMAP-clean (see docs/PROVENANCE.md).
"""

from .api import Candidate, MappingProposal, MappingSettings, proposals, read_tables, score
from .model_store import ModelIntegrityError, load_model

__all__ = [
    "Candidate",
    "MappingProposal",
    "MappingSettings",
    "ModelIntegrityError",
    "load_model",
    "proposals",
    "read_tables",
    "score",
]
