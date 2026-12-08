"""Public API of ``edaip_mapping`` (v2: learned, calibrated, capped confidence).

The v1 scorer copied from IMAP-clean (fixed 0.6/0.25/0.15 blend, name-only cap 0.6, pickled
model) was retired in phase 2; see docs/PROVENANCE.md. Reading CSVs as text still uses IMAP's
``csv_typing`` so uploads are typed exactly as before.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .vendored.csv_typing import read_csv_as_text


def read_tables(paths: list[str | Path]) -> dict[str, pd.DataFrame]:
    """Read CSV files as text (table name = file stem), exactly as IMAP does."""
    return {Path(p).stem: read_csv_as_text(Path(p)) for p in paths}
