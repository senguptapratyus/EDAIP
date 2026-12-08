"""EDAIP data-quality package: read-only assessment and cleaning *proposals*.

The core logic is copied from DQ_Validator with small, marked changes (see docs/PROVENANCE.md).
"""

from .api import CleaningProposal, assess, column_types, load_table, propose_cleaning
from .infer import RuleCandidate, infer_rules
from .score import quality_score
from .settings import DQSettings

__all__ = [
    "CleaningProposal",
    "DQSettings",
    "RuleCandidate",
    "assess",
    "column_types",
    "infer_rules",
    "load_table",
    "propose_cleaning",
    "quality_score",
]
