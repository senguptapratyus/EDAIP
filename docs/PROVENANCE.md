# Provenance of copied code

Code copied from the two existing projects. The originals were **not modified**; files were read
from them only. Every change made after copying is marked in the code with an `# EDAIP:` comment.
Copied code lives in `packages/*/…/vendored/` and is excluded from ruff, so its diff against the
original stays readable. Line endings were normalised to LF when copying.

## DQ_Validator → `packages/data_quality/edaip_dq/vendored/`

Source: `E:\LR 1\DQ_Validator`, working tree on 2026-12-08. Git HEAD is `10020a7`, but the copied
files are **not** at that commit: `assessment_first_pipeline.py` and `llm/llm_client.py` have
uncommitted changes and `rules_engine/default_cleaning.py` is untracked. The SHA-256 of each
source file is therefore the reference.

| Copied to | Original file | Original SHA-256 |
|---|---|---|
| `assessment_first_pipeline.py` | `assessment_first_pipeline.py` | `64d25ade3ee995f1d58ee00d552943600241d5bc4e42555376eb4aee5cd09c99` |
| `default_cleaning.py` | `rules_engine/default_cleaning.py` | `4c533c199b5ce29c7398f349cc8433f2c7dc7128553c780ca02cff18449a9099` |
| `llm_client.py` | `llm/llm_client.py` | `087e2293ce622b3ea11336d9f554b822b6028cbd7f03abd8dc24be5b8ebb994b` |

Not copied: the Streamlit and Flask dashboards, the legacy agentic pipeline, Neon storage, scripts,
and every file that contains the hard-coded Neon connection string.

### Changes after copying

| File | Change | Why |
|---|---|---|
| all | package-relative imports | it is now a package |
| `assessment_first_pipeline.py` | removed import-time `warnings.filterwarnings`, langchain logger tweaks, `logging.basicConfig` | changed the host's global logging/warning state |
| `assessment_first_pipeline.py` | `__init__` takes `llm_client=`; default is a disabled client. No longer reads `config/local.yaml` from the working directory | configuration comes from the platform; LLM optional and off by default |
| `assessment_first_pipeline.py` | `generate_assessment_report()` → `build_report()`: same dict, no files, no `timestamp`/`data_file` | the package must not write files; the platform stores reports |
| `assessment_first_pipeline.py` | `perform_cleansing(…, preview)` → `propose_cleansing(…)`: same logic, returns `cleaned`, `changes`, `dropped`, `summary` instead of writing four files | cleaning is only ever a proposal; applying it is the platform's job after review |
| `assessment_first_pipeline.py` | CLI `main()` not copied | not used |
| `assessment_first_pipeline.py`, `default_cleaning.py` | 4 × `dtype == object` → `_is_text_dtype()` (object **or** string dtype) | **pandas 3 bug:** text columns read with `dtype=str` are no longer `object`, so these checks silently skipped every column (0 cells cleaned, invalid dates not detected) |
| `default_cleaning.py`, `assessment_first_pipeline.py` | `_parse_dates()` parses year-first values (`2024-06-08`, `2024/02/01`) with `dayfirst=False`; the assessment's invalid-date check uses it too | **pandas 3 bug:** with `format='mixed', dayfirst=True`, pandas 3.1.2 swaps day and month even in ISO dates (`2024-06-08` → 2024-08-06). pandas 2.2.3 did not. Without the fix, 18 dates in the fixture were silently changed, and ISO dates with day > 12 would be counted invalid |
| `llm_client.py` | removed import-time `load_dotenv()` | global side effect; it searches upward from the file and could load another project's `.env` |
| `default_cleaning.py`, `assessment_first_pipeline.py` | every tuning literal (null/boolean tokens, currency symbols, punctuation map, rule and check phrases, date patterns, type-detection shares, sample size and seed, detection precedence, phone digit bounds, category limits, output formats, severities, uniqueness and report thresholds, LLM batch sizes) is read from `edaip_dq.settings.active()`; each change carries an `# EDAIP: was …` comment. No settings installed → `SettingsNotInstalledError` | phase 2, step 1 (docs/DQ_IMAP_PLAN.md §3.1): no hardcoded values; values live in the config registry (`configs/defaults/quality.yaml` seeds, per-client overrides). The seed values equal the original literals, so the goldens pass unchanged |
| `assessment_first_pipeline.py` | LLM fallback test `errors*2 >= n` → `errors >= share*n` | same result at the seed share 0.5; the share is now configurable |
| `assessment_first_pipeline.py` | `detect_violations()` records every check that ran (dimension, column, issue, severity, values checked, failures) in `report['checks']`, including checks that found nothing; the near-unique duplicate check records its zero result too | input to the quality score (plan §3.2), whose denominator counts clean checks. Existing report keys are unchanged (goldens green) |

### How equivalence is proven

`tests/characterisation/dq/make_golden.py` ran the **original** code (byte-identical copy, hashes
above recorded in `golden/_meta.json`) under pandas 2.2.3, numpy 2.2.6, python-dateutil
2.9.0.post0, LLM disabled and `.env` loading stubbed, on the fake fixture
`tests/fixtures/dq/customers_messy.csv` (+ the same data as XLSX). It recorded 8 golden outputs:
assessment with and without rules, XLSX, and cleaning previews for all three dedup methods,
custom rules and XLSX.

`tests/characterisation/test_dq_golden.py` runs the copied code on pandas 3.1.2 and requires the
same results: identical report dicts, identical change/drop/cleaned CSV text, identical summaries.
Result: **all 10 tests pass**.

Accepted differences (normalised in the test, nothing else):

- `column_profiles[*].data_type` says `str` on pandas 3 where pandas 2 said `object`.
- The summary has no `preview` key, because the package only ever proposes.

### Behaviour of the original that is kept (not "fixed"), for review

- If any value in a date column has a time, every value in that column gets `HH:MM:SS`
  (`2024-01-15` → `2024-01-15 00:00:00`).
- Exact duplicate rows also count as "Duplicate Values in Near-Unique Column" in every column
  that is otherwise unique (7 columns in the fixture).
- Custom-rule phrasings the fallback can't interpret are reported as `not applied`/`skipped`,
  not errors.
- pandas 3.1 warns that `DataFrame.drop(inplace=True)` (in `rule_drop_empty_rows`) will be removed
  in pandas 4. It works today; change it when upgrading pandas.

### Vendored file hashes (after changes)

| File | SHA-256 |
|---|---|
| `assessment_first_pipeline.py` | `06bda629f4de1407d3e0d43937d114be28ece81b30d8dcc76ab5e812959154f2` |
| `default_cleaning.py` | `e6189b13cd2f1ca658e4dc07d501fb38759f5acdca62b70d67ebf99d6fd4948d` |
| `llm_client.py` | `08c761c4b35887c1a7aefcddb43ef7e74b18dce248132d46cd678f545eb8313d` |

## IMAP-clean → `packages/mapping/edaip_mapping/`

Source: `E:\LR 1\IMAP-clean`, working tree on 2026-12-08. Git HEAD is `c311dfa`, but `src/features.py`
and `src/profiler.py` have uncommitted changes and `src/mapping_service.py`,
`ingestion/neon_dataset.py` and the active model file are untracked. SHA-256 is the reference.

| Copied to | Original file | Original SHA-256 |
|---|---|---|
| `vendored/text_sim.py` | `src/utils/text_sim.py` | `41e3ab2d15936ced8f056c08db21600ce4b5f1f1d744bb8b027c638840c0d871` |
| `vendored/io_utils.py` | `src/utils/io_utils.py` | `8f3119130d473627f12dbbc8faf83c73f6dd94bb84375850053db5375b12cc5c` |
| `vendored/profiler.py` | `src/profiler.py` | `b0dd14e918a88d7532f1b90511c33b98ca29a1321bec82f29f962e2a1d9e5aa9` |
| `vendored/features.py` | `src/features.py` | `8afa7e8e5586680d2e7913d4210fdf5a595f53f2a28d4f4eceb303cdff5d7ee4` |
| `vendored/mapping_service.py` | `src/mapping_service.py` | `afd3db37d87f21eaf03e026cee347ab0dc3dec509866a03b9faf9ce4ec8d2b03` |
| `vendored/csv_typing.py` | 4 functions + regexes from `ingestion/neon_dataset.py` | `d561455d431363b5c9191357a0d678dce82d6d0a9729034c22480ee1a95e650d` |
| `models/model_registry.json` | `models/model_registry.json` (unchanged) | `7ea91711c8858540212d01491f26bd4b18df154f20ef9592459b35d59ce0c189` |
| `models/schema_mapper_20261204_061735.pkl` | same (the ACTIVE model, unchanged) | `a276a6c72995dc4ec0ad96647c7700c527504b744c614fc977521e4f4dad9635` |

The pickle references only NumPy and scikit-learn classes (checked with `pickletools`, without
loading it). It must be loaded with scikit-learn 1.9.1, so `edaip-mapping` pins numpy 2.5.5,
pandas 3.1.2, scikit-learn 1.9.1 and scipy 1.18.1, the versions it was trained with.

Not copied: the Streamlit dashboard, Neon/S3 ingestion and prediction CLIs, training code,
`governance/` (it reads score keys `score_candidates` never produces), the TF-IDF agent, the archived
models, and the broken `docker-compose.yml`/`dockerfile`.

### Changes after copying

| File | Change | Why |
|---|---|---|
| `profiler.py`, `features.py`, `mapping_service.py` | package-relative imports (`src.*`, `.utils.*` → `.`) | flattened into one package |
| `mapping_service.py` | `load_active_model()` and the `ModelRegistry` import removed; replaced by `model_store.py` (new code) | the registry stores Windows paths (`models\x.pkl`) relative to the working directory, which break on Linux; the pickle was loaded without any integrity check |
| `csv_typing.py` | `infer_pg_type`, `read_csv_as_text`, `_coerce`, `frames_from_csv_text` and their regexes copied out of `neon_dataset.py`, bodies unchanged | the original module imports psycopg2, calls `load_dotenv()` and imports the Neon client at import time |
| `features.py` | comment only, at the `dtype == "object"` check | **kept on purpose:** under pandas 3 this branch never runs, so two string features are always 0. The model was trained that way; changing it would change every score |
| `model_store.py` (new, retired in phase 2) | reads the original registry, resolves the active file next to it with `PureWindowsPath(...).name`, checks SHA-256 against `models/SHA256SUMS`, then unpickles | a replaced pickle can run arbitrary code |

### How equivalence is proven

`tests/characterisation/mapping/make_golden.py` ran the **original** code and model (byte-identical
copy; hashes above recorded in `golden/_meta.json`) with Python 3.12, numpy 2.5.5, pandas 3.1.2,
scikit-learn 1.9.1, the way IMAP's dashboard scores uploads (CSV as text → `frames_from_csv_text` →
`score_candidates`, top_k 10, weights 0.6/0.25/0.15, name-only cap 0.6, 1,000 rows), on fake tables
generated by `tests/fixtures/mapping/make_fixtures.py` (3 table pairs with data, 1 header-only pair).

`tests/characterisation/test_mapping_golden.py` requires all 230 candidate rows to match: same order,
same strings, floats within 1e-9; the same inferred column types; the same model and feature list.
It also checks scoring is deterministic, inputs are not modified, and a tampered model is refused.
Result: **all pass on Windows**. The same comparison was run inside the Linux backend image
(`edaip-backend:dev`, Debian, no network): 230/230 candidates match to 1e-9, and DQ cleaning matches
its golden output too. The model registry stores a Windows path; `model_store.active_model_path()`
reads only its file name, so it resolves the same way on both systems.

### What the baseline shows (for review, not changed)

- 21 of 23 rank-1 picks are the right column. Wrong: `LEG_CLAIM.CLM_TXT → claim_status` (should be
  `description`) and `LEG_CLAIM.POL_NO → LP_POLICY.policy_number` (right column, wrong table).
- **No mapping reaches 0.90** (best 0.843). With the plan's threshold, every mapping goes to a person.
- Many data-backed pairs get the same model score (0.1678), e.g. dates, emails and phone numbers:
  the model separates them poorly; their confidence comes mostly from name similarity.
- Header-only tables are scored on names only and capped at 0.6 by design.

### Retired in phase 2 (2026-12-08): the v1 scorer, its model and its goldens

Approved with docs/DQ_IMAP_PLAN.md (section 7). The v1 score was a fixed blend
`0.6 x model + 0.25 x name + 0.15 x table`, capped at 0.6 without data, from a pickled scikit-learn
model; the brief requires weights to be learned and confidence to be calibrated and capped below 1.
Mapping v2 (`profile.py`, `signals.py`, `model.py`, `scoring.py`, `confidence.py`, `prior.py`; new
EDAIP code, nothing copied) replaces it. Removed from this repository:

| Removed | Was | Replaced by |
|---|---|---|
| `vendored/mapping_service.py`, `features.py`, `profiler.py`, `io_utils.py`, `text_sim.py` | v1 candidate scoring and its 13 scale-dependent features | 17 scale-free signals (`signals.py`), learned weights |
| `models/schema_mapper_20261204_061735.pkl`, `model_registry.json`, `SHA256SUMS`, `model_store.py` | pickled VotingClassifier and its loader | `models/prior_v0.json` (logistic regression as JSON, trained on synthetic data by `scripts/train_mapping_prior.py`) |
| weights 0.6/0.25/0.15, `name_only_cap` 0.6, `top_k` 10 (`configs/mapping.yaml`) | hand-set blend | learned coefficients; ceiling `mapping.confidence_ceiling` 0.97 |
| pins scikit-learn 1.9.1, scipy 1.18.1 | needed to unpickle the model | nothing (no pickle) |
| goldens `test_scores_match_the_original`, `test_bundled_model_is_the_original_active_model`, `test_scoring_is_deterministic_and_leaves_inputs_alone`, `test_tampered_model_is_refused` | pinned v1 behaviour | `tests/mapping/test_model_v2.py`, `test_confidence_ceiling.py` |

Kept: `vendored/csv_typing.py` (CSV read as text, PostgreSQL type inference) and its golden
(`test_ddl_types_match`). The golden JSON file still holds the original 230 candidates for the record,
and `make_golden.py` still documents how they were recorded. The originals in `E:\LR 1\IMAP-clean`
are untouched.

### Vendored file hashes (after changes)

| File | SHA-256 |
|---|---|
| `vendored/csv_typing.py` | `47aac5b59316808e06d3d362e823b4dc49abdcc35c776ac861aa91d91882b360` |

## External test data (downloaded, never committed)

| Dataset | Where it comes from | Licence | Local path | Used by |
|---|---|---|---|---|
| Olist Brazilian E-Commerce | https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce (Kaggle API, `olistbr/brazilian-ecommerce`) | CC BY-NC-SA 4.0 (non-commercial; attribution; share-alike) | `data/external/olist/` (git-ignored) | `edaip_synth.olist`, `tests/mapping/test_olist.py` (marker `kaggle`) |

The answer key `tests/fixtures/olist/answer_key.csv` and the target warehouse schema it implies are
written for EDAIP; they contain column names only, no Olist rows.
