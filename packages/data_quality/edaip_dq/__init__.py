"""EDAIP data-quality package: read-only assessment and cleaning *proposals*.

The core logic is copied from DQ_Validator with small, marked changes (see docs/PROVENANCE.md).
"""

from .api import CleaningProposal, assess, load_table, propose_cleaning

__all__ = ["CleaningProposal", "assess", "load_table", "propose_cleaning"]
