"""EDAIP schema mapping v2: scale-free signals, a learned logistic model stored as JSON, and a
hard confidence ceiling (docs/DQ_IMAP_PLAN.md section 2)."""

from .api import read_tables
from .confidence import CeilingError, finalise
from .model import LogisticModel
from .prior import load_prior
from .scoring import Candidate, MappingProposal, MappingSettings, proposals, score
from .signals import FEATURES

__all__ = [
    "FEATURES",
    "Candidate",
    "CeilingError",
    "LogisticModel",
    "MappingProposal",
    "MappingSettings",
    "finalise",
    "load_prior",
    "proposals",
    "read_tables",
    "score",
]
