"""Synthetic datasets with known answers (docs/DQ_IMAP_PLAN.md section 5.1).

* ``schema_pair(seed, "clean" | "ambiguous")``: source and target tables plus a mapping answer key.
* ``inject(df, kinds, seed=...)``: quality problems with a label per problem.
* ``corpus(seeds)``: many pairs for training the mapping prior (never the test seeds).
"""

from .generate import SchemaPair, corpus, schema_pair
from .quality import DEFAULT_RATES, EXPECTED_FINDING, Injected, inject

# Seed ranges are disjoint so test data is never in the training corpus.
TEST_SEEDS = {"clean": 1001, "ambiguous": 2001, "clean_batch2": 1002, "ambiguous_batch2": 2002}
PRIOR_SEEDS = range(10_000, 10_060)

__all__ = [
    "DEFAULT_RATES",
    "EXPECTED_FINDING",
    "PRIOR_SEEDS",
    "TEST_SEEDS",
    "Injected",
    "SchemaPair",
    "corpus",
    "inject",
    "schema_pair",
]
