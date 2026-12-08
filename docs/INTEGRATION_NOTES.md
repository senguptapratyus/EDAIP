# EDAIP v2: Integration Notes (Step 0)

Status: **approved 2026-12-08** with the defaults in section 7, plus one change:

> **Decision (2026-12-08): no local LLM.** The platform does not use Ollama. LLM features use a
> hosted, OpenAI-compatible API (default: Groq free tier, the provider DQ_Validator already
> used). It is **optional**: with no API key every feature still works using the rule-based
> fallbacks. This overrides the brief's "local models (Ollama)" rule. It applies only to the new
> project; the original folders are unchanged. Note: when enabled, column names and a few
> sample values are sent to the provider (see Admin → LLM).
>
> Where this document says "Ollama" below, read "the configured hosted LLM".
>
> **Changes made while building Phase 0** (see `docs/TASKS.md`): the compose file has no Ollama
> profile; MinIO is built from its source tag (`RELEASE.2025-10-15T17-29-55Z`) because ready-made
> MinIO images are no longer published on Docker Hub or Quay; the `source` table moves to Phase 1.

Sources read: `E:\LR 1\DQ_Validator` (working tree + git history) and `E:\LR 1\IMAP-clean`.
Both originals were read only. To check behaviour, both were copied (without `.git`, `.venv`,
`output/` and `.env*`) to a scratch folder outside the project and run there.

> **Blocker:** `docs/` did not exist and no plan document or specification PDF was found
> anywhere under `E:\LR 1`. Everything below that refers to "the plan" uses only the summary
> in the task brief (G1–G10 gates, medallion layers, thresholds 0.90 / 0.80, phases 0–8).
> Gate definitions, the DQ score formula, the mapping confidence formula and the canonical
> schema still need to be checked against the real documents. See [Open questions](#7-open-questions).

---

## 1. Summary

| | DQ_Validator | IMAP-clean |
|---|---|---|
| What it is | Data-quality assessment and rule-based cleaning of one CSV/Excel file | **IntelliMap** (name from `dashboard.py` and `.streamlit/config.toml`; the acronym is not expanded anywhere in the code): proposes column-level source→target schema mappings |
| Core that works today | `assessment_first_pipeline.DQAssessmentFirst` + `rules_engine/default_cleaning.py` | `src/mapping_service.score_candidates` + active scikit-learn model |
| UI | Streamlit (`dashboard_final.py`), Flask (`hitl_dashboard/`). **Not** mixed into the core | Streamlit (`dashboard.py`). **Not** mixed into the core |
| Runs here? | Yes, but **only correctly on pandas 2.x** (see 2.7) | Yes, on Python 3.12 + the pinned versions in 3.2 |
| Tests | 3 test files: 6 pass, 5 fail, 1 file can't be collected. **None cover the core pipeline** | **None** |
| Secrets | **Neon password hard-coded in 3 tracked files and in git history** | `.env` holds DB, AWS and OpenAI keys; not committed. `.venv` (1,333 files) is committed |
| Reuse verdict | Reuse core with small, test-guarded changes | Reuse core almost as-is; extract helpers out of the DB module |

---

## 2. DQ_Validator

### 2.1 What it does
It profiles a tabular file, finds data-quality violations in six dimensions, checks
user-written plain-English assessment rules, and proposes cleaning: either 14 generic
default rules or the user's own plain-English rules, then deduplication. A `--preview` mode
writes a proposal (`_PREVIEW_`, `_changes.csv` with one row per changed cell and
`_dropped.csv` with one row per removed row) instead of a final file. The Streamlit
dashboard adds review/approve and an audit trail in Neon Postgres.

The repo also contains an older "agentic" pipeline (`cli.py`, `agents/`,
`deterministic_engine/`, `semantic_engine/`, `hybrid_runtime.py`) that uses LangChain and
Ollama. It reads sample files under `data/` that are **no longer present** (`data/` is
empty) and does not run as shipped. 112 files are deleted or modified in the working tree
relative to git HEAD, which is mostly the removal of ~80 one-off scripts.

### 2.2 Entry points
| Entry | File | Notes |
|---|---|---|
| Pipeline CLI | `assessment_first_pipeline.py` `main()` | `--data-file`, `--fast`, `--assessment-rules-file`, `--clean`, `--clean-rules-file`, `--dedup-method`, `--preview`. Prints `REPORT_FILE=` / `PREVIEW_FILE=` markers on stdout |
| Streamlit dashboard | `dashboard_final.py` (1,333 lines) | Calls the pipeline **as a subprocess** (lines 657, 1029) and parses the stdout markers |
| FastAPI | `fastapi_server.py` | `/health`, `/data`, `/rules`, `/assessment`, `/clean`, `/download_cleaned`, `/latest_assessment` |
| Agentic CLI (legacy) | `cli.py` | Local mode needs missing `data/*.csv`; other modes start Streamlit |
| Flask HITL (legacy) | `hitl_dashboard/server.py` | Bootstrap via CDN, Ollama at a hard-coded URL |

### 2.3 Inputs and outputs
- **In:** one CSV/XLSX/XLS, **read entirely as text** (`dtype=str`) so leading zeros are kept.
  Optional rules as `{column: rule}` JSON or CSV `Column,Rule`.
- **Out (files, relative to the current working directory):**
  `output/Assessment_Report_<ts>.json|.txt`, `output/<stem>_{PREVIEW|CLEANED}_<ts>.csv`
  + `_changes.csv`, `_dropped.csv`, `_summary.json`.
- **Report shape:** `summary`, `column_profiles`, `column_types`,
  `violations_by_dimension{dim: [{column,type,severity,count,percentage}]}`,
  `violations_by_column`, `assessment_rule_results`. It has **counts only, no row indices**
  for assessment violations. Cleaning previews do have row-level detail (`source_row`).
- **Out (DB):** `data_io/neon_store.py` creates 7 tables in Neon (`dq_datasets`,
  `dq_dataset_rows`, `dq_assessments`, `dq_cleaning_previews`, `dq_audit_runs`,
  `dq_audit_changes`, `dq_cleaned_rows`). It falls back to `output/audit/` JSON. Only the
  dashboard calls it.

### 2.4 Dependencies and Python version
- README says Python ≥ 3.9. The code uses `int | None` in signatures, so it actually needs **≥ 3.10**.
- `requirements.txt` is **fully unpinned** (`pandas>=2.0.0` …). It also lists streamlit,
  plotly, Flask, langchain, langgraph, langchain-community and ollama, which the core does
  not use. The core needs only: pandas, numpy, pyyaml, python-dateutil, requests,
  python-dotenv, openpyxl (for Excel).
- The default LLM is **Groq hosted `openai/gpt-oss-120b`** (`config/local.yaml`). This needs an
  outside account and sends column names plus up to 6 sample values per column to Groq.
  `llm/llm_client.py` already supports `provider: ollama`.

### 2.5 Logic vs UI separation
The good news: **no Streamlit or Flask import is in the core.**
- UI-only files (do **not** copy): `dashboard_final.py`, `dashboard/*`, `hitl_dashboard/*`.
- The core (`assessment_first_pipeline.py`, `rules_engine/default_cleaning.py`,
  `llm/llm_client.py`) has no UI code, but it mixes **I/O with logic**:
  - `DQAssessmentFirst.__init__` opens `config/local.yaml` relative to the working directory (line 41).
  - `load_data()` reads the file itself (line 47).
  - `generate_assessment_report()` writes JSON/TXT into `./output` (lines 503–587).
  - `perform_cleansing()` writes 4 files into `./output` (lines 657–682).
  - `llm/llm_client.py` calls `load_dotenv()` at **import time** (global side effect).
  - `logging.basicConfig(level=INFO)` runs at import time (line 23), which hijacks the host's logging.
- Audit and review logic lives **in the Streamlit file** (`build_review_outcome`,
  `build_audit_run`, lines 356–447). It will be re-implemented in the backend's review
  service. Its field list is a useful reference for the `review_item` and `audit_event` schema.

### 2.6 Reusable as-is vs small changes
| Item | Verdict |
|---|---|
| `rules_engine/default_cleaning.py`: type detection (`detect_column_types`), 14 default rules, `apply_default_rules(df, cell_log)`, `text_rule_to_transform`, `parse_number`, `choose_dayfirst`, `NULL_TOKENS`, regexes | **Reuse as-is.** Pure functions on DataFrames, no I/O. Needs the pandas-3 fix (2.7) |
| `DQAssessmentFirst.detect_violations` + `_apply_assessment_rules` + `_heuristic_check` | **Reuse, small change:** take a DataFrame and an LLM client by injection, and return the report instead of keeping it on `self` |
| `DQAssessmentFirst.perform_cleansing` + `_collect_cell_changes` + `_apply_custom_rules` | **Reuse, small change:** split into `propose_cleaning()` (pure: returns cell changes + row drops) and keep file writing out of the package. Applying the changes moves to the platform's CleaningService |
| `_compile_lambda` / `_llm_build_checks` / `_llm_build_transformations` | **Reuse with isolation** (see 2.8, security) |
| `llm/llm_client.py` | **Reuse, small change:** remove import-time `load_dotenv`, take the config from the caller, default to Ollama |
| `profile_data` | Reuse the non-LLM part. The per-column LLM "issues" are free text (`response[:200]`) and are only usable as advisory notes |
| `deterministic_engine/assessment_engine.AssessmentEngine` (scores) | **Do not use in the main path.** It belongs to the legacy pipeline and expects `RuleExecutionResult` objects the current pipeline doesn't produce. Its formula is recorded in 2.9 for comparison |
| `data_io/correction_index.py`, `local_store.py` (learned corrections) | Possible later reuse (Phase 3+, "suggest from past approvals"), always as proposals. Not in Phase 0–2 |
| `agents/*`, `cli.py`, `semantic_engine/*`, `hybrid_runtime.py`, `rules_parser.py`, `data_io/neondb_store.py`, `s3_source.py`, `db_helpers.py`, `scripts/*` | **Do not copy.** Legacy, broken or Neon-specific |

### 2.7 Critical finding: silent wrong results on pandas 3
The core checks `series.dtype == object` in 4 places:
`assessment_first_pipeline.py:248, 257` and `rules_engine/default_cleaning.py:157, 200`.
pandas 3 reads `dtype=str` as the new `str` dtype, not `object`, so these branches never run.
Measured on the same 7-row fake file:

| | pandas 2.2.3 | pandas 3.1.2 |
|---|---|---|
| Violations found | 23 | 18 (invalid date not detected) |
| Cells changed by default cleaning | 23 | **0** (no error raised) |

`requirements.txt` allows pandas 3, so a fresh install today gets the broken behaviour.
**Plan:** capture the characterisation baseline under pandas 2.2.3 (the behaviour the README
describes). Then change the 4 checks to `is_object_dtype(s) or is_string_dtype(s)` so the
package gives the same results on pandas 3, and prove it with the same golden tests.

### 2.8 Hard-coded paths, secrets, global state, format assumptions
- **Secrets (action needed by you):** a Neon connection string **with password** is hard-coded in
  `data_io/db_helpers.py:11`, `scripts/fetch_neon.py:16` and `scripts/load_neon_tables.py:27`.
  It is also in **git history** of `assessment_first_pipeline.py`, `dashboard_final.py` and
  `check_rule_tables.py`. Please **rotate that Neon password**. None of these files will be copied.
- `.env` holds `GROQ_API_KEY` and `DATABASE_URL`. It is git-ignored and was not copied or printed.
- Paths relative to the working directory: `config/local.yaml`, `output/…` (see 2.5).
  `fastapi_server.BASE_DIR = Path.cwd()`.
- Hard-coded `http://localhost:11434` (Ollama) in several legacy files.
- Global state: import-time `load_dotenv()` and `logging.basicConfig`. Results are kept on
  `self` across calls, so a pipeline object is single-use.
- Format assumptions: CSV is read with the default comma separator and UTF-8. Rule CSVs are
  read as `latin-1`. Excel reads only the first sheet. Everything is read as text. Dedup
  compares whole rows exactly.
- **Security:** LLM-written `lambda` code is run with `eval` behind a string blacklist
  (`__`, `import`, `exec` …) and restricted builtins. This is a reasonable effort, but a
  blacklist sandbox is not a security boundary. LLM code would run inside the API process.

### 2.9 Scores and how they compare with the plan
- The pipeline the dashboard uses (`assessment_first_pipeline`) produces **counts per
  dimension and per rule, with no score.**
- The legacy `AssessmentEngine` score: completeness = non-missing cells / all cells × 100.
  Validity, consistency and accuracy = 100 − 2 × number of violations (min 0).
  Uniqueness = 100 − 3 × number of violations. Overall = unweighted mean.
- **Disagreement to resolve:** I cannot compare this with the plan's DQ formula because the
  plan is missing. I will **not** invent or change a score. Once I have the plan, I'll add
  the plan's formula as a separate function next to the counts and report any differences.

### 2.10 Gaps compared with the plan (from the brief)
- **Timeliness and Accuracy** exist as dimension buckets, but no built-in check fills them.
  They are filled only by user-written rules.
- Assessment violations have **no row indices**, so a review item can't show affected rows
  for an assessment finding. A small addition is needed: return indices, capped, for example
  the first N.
- No overall or per-dimension score in the active pipeline (see 2.9).
- Profiling is minimal: no min/max, distributions, patterns or outliers.
- No referential or cross-table checks. Consistency only covers case and spacing.
- "Custom assessment settings" (Phase 2): only quick/deep mode, the rules and the dedup method
  exist today. Thresholds like `DETECT_THRESHOLD = 0.8` are module constants and should move to YAML.
- Assessment and cleaning are in **one class**. The plan needs read-only assessment and a
  separate cleaning service, so they will be split.
- No PII flagging.

### 2.11 Existing tests
| File | Result (pandas 2.2.3, Py 3.12) |
|---|---|
| `tests/test_config_validator.py` | 6 passed (tests the legacy config validator only) |
| `tests/test_cli.py` | 5 failed: imports `get_failed_count` and `ensure_dir`, which no longer exist |
| `tests/test_learning_store.py` | cannot be collected (`langchain_community` is not installed) |
| `tests/run_remediation_test.py` | script, not a test |

**No test covers `assessment_first_pipeline` or `default_cleaning`.** Characterisation tests have to be written from scratch.

---

## 3. IMAP-clean (IntelliMap)

### 3.1 What it does
Given source tables and target tables (as DataFrames, plus a DDL type map), it scores
(source column, target column) candidates and ranks them per source column:
1. **Candidate generation:** for each source column, the top-K target columns by
   column-name similarity (K = 10). Ties are broken by table-name similarity, ignoring a
   shared prefix such as `LEG_` / `LP_`.
2. **Features** (`src/features._pair_features`): name similarity, normalised exact name,
   DDL type family, length difference, null-ratio gap, distinct-count gap, top-value
   overlap, value overlap, mean/std difference, string-length difference, value-pattern score.
3. **Model:** a scikit-learn `Pipeline(StandardScaler → soft VotingClassifier(RandomForest,
   HistGradientBoosting))`, pickled. The active model uses **10 data-only features**
   (names are excluded and blended in afterwards).
4. **Score** (`mapping_service.score_candidates`):
   `match_score = (0.6·ml + 0.25·name + 0.15·table) / 1.0` when both columns have data.
   Without data: `(0.25·name + 0.15·table) / 0.40 × 0.6`, so a **name-only match is capped at 0.6**.
   Output columns: `source_table, source_column, target_table, predicted_target_column,
   match_score, ml_score, name_score, table_name_score, evidence, rank`.

Also present: training from Neon (`training/train_from_neon.py`), a model registry with
CANDIDATE/ACTIVE/ARCHIVED states and rollback (`training/model_registry.py`), a TF-IDF
"verification agent" (`src/agent.py`, not used by the dashboard), an S3/Neon prediction
CLI (`src/predict.py`), a governance module (`governance/`, not connected, see 3.9), and ETL
spec generation (`generate_mappings.py`).

### 3.2 Entry points, dependencies, Python version
| Entry | Status |
|---|---|
| `dashboard.py` (Streamlit, port 8502) | Works with Neon or uploaded CSVs. This is the real working path |
| `src/predict.py` | Needs Neon `connection_id` metadata **and** S3. Can't run locally |
| `training/train_from_neon.py`, `ingestion/neon_dataset.py` | Need Neon |
| `docker-compose.yml` / `dockerfile` | **Broken:** runs `python -m Schema_Mapping.src.predict`, a module that doesn't exist |
| `benchmarks/*.py` | Run locally on header rows |

- The active model was pickled with **Python 3.12, scikit-learn 1.9.1, NumPy 2.5.5 and
  pandas 3.1.2** (from IMAP's own `.venv` and the pickle). NumPy 2.5 needs Python ≥ 3.12.
  The pickle **must be loaded with exactly scikit-learn 1.9.1**.
- `requirements.txt` is unpinned. It lists xgboost and matplotlib (used only by the
  dashboard), and xgboost isn't used anywhere. `catboost_info/` exists, but catboost is
  neither used nor listed.

### 3.3 Logic vs UI separation
- `dashboard.py` is the only UI file. It imports `score_candidates` and `load_active_model`.
  The core has **no Streamlit**.
- Coupling problem: the pure CSV helpers `read_csv_as_text`, `frames_from_csv_text`,
  `infer_pg_type` and `_coerce` live in `ingestion/neon_dataset.py`. That file imports
  `psycopg2` at module level, so the helpers can't be used without the DB driver.
  **Small change:** move them into a `typing.py` module in the package.
- ETL-spec generation (`generate_etl`) is inside `dashboard.py` (line 401). It is a
  candidate for Phase 4, re-implemented from approved mappings.

### 3.4 Reusable as-is vs small changes
| Item | Verdict |
|---|---|
| `src/utils/text_sim.py` | As-is |
| `src/profiler.profile_tables` | As-is (`profile_all` depends on `io_utils`; skip it) |
| `src/features._pair_features`, `_has_real_data`, `_extra_data_features`, `_pattern_score`, `_dtype_family` | As-is. Must keep exact behaviour because the model was trained on it |
| `src/mapping_service.score_candidates`, `common_prefix`, `table_similarity` | As-is |
| `load_active_model` + `training/model_registry.py` | **Small change:** the registry stores Windows paths (`models\\schema_mapper_….pkl`), which break on Linux. Resolve them with pathlib relative to the registry file. Also verify the pickle's SHA-256 before loading |
| CSV typing helpers from `neon_dataset.py` | Extract (3.3) |
| `src/agent.py` (TF-IDF verifier, type inference) | Not in Phase 4 scope. Could be an extra review signal later |
| `governance/*` | Do not reuse as-is (3.9) |
| `src/predict.py`, `config.py`, `merge.py`, `synonyms.py`, `generate_tables.py`, `check_neon_connection.py`, `metadata/`, `ingestion/{db_client,s3_client,context,normalizer,…}` | Do not copy |
| Training code (`training/train_from_neon.py`, `src/train.make_model`) | Copy later (Phase 4+) only if retraining is in scope. It is Neon-bound today |

### 3.5 Verified behaviour
On a copy, with 2 table pairs (LEG_CLAIM→LP_CLAIM, LEG_AGENCY→LP_AGENCY, 500/200 rows):
210 candidates scored in 0.64 s. Two runs gave **identical** output (deterministic), so a
golden-file test is feasible. All 21 rank-1 picks matched the same-named target column.
match_score ≥ 0.90: **5 of 21**. ≥ 0.70: 11 of 21.

### 3.6 Hard-coded paths, secrets, global state, format assumptions
- `configs/config.yaml` uses `root: data\source` (backslash, Windows-only).
- `models/model_registry.json` stores backslash paths.
- Relative defaults throughout: `outputs/…`, `configs/…`, `models`.
- `.env` holds DB, AWS S3 and OpenAI credentials. It is not committed and was not copied.
  `.env.previous_neon` also exists. **`.venv` (1,333 files) is committed** in git.
- `config.yaml` `table_pairs` look **misaligned** (e.g. `LEG_PROVIDER → LP_POLICY`,
  `LEG_RIDER → LP_USER`). Only the legacy `src/train.py` uses them, but this is a sign the
  file shouldn't be trusted as ground truth.
- Pickle loading runs arbitrary code if the file is replaced. It must load only the bundled
  file, checked by hash.
- Input assumption: one CSV per table, read as text; types are inferred by regex.

### 3.7 pandas-3 latent signal loss
`src/features.py:97, 128` check `dtype == "object"`. Under pandas 3 (which the active model
was trained and runs on) text columns are `str`, so `avg_strlen_diff` and the string branch
of `pattern_score` are **always 0** for text. Training and inference agree, so scores are
self-consistent. Fixing it would change scores and require retraining, so **I will not change
it silently.** I'm recording it here as a known limitation.

### 3.8 Model quality (what the registry says)
Active model: AUC 0.956, AP 0.609, **F1 0.42**, with labels generated by fuzzy name matching
(`paired_name_match>0.7`). The earlier models with AUC 0.9999 were trained on labels derived
from the same name features. That is label leakage, so those numbers are not real accuracy.
There is no human-verified test set. Mapping quality is **unmeasured**.

### 3.9 Scores that disagree with the plan
| Setting | IMAP today | Plan (brief) |
|---|---|---|
| Auto-approve threshold | `governance/review_policy.py`: **0.85**. The dashboard slider defaults to **0.70**; `predict.threshold` **0.70**; agent `combined_min` **0.70** (YAML) but **0.50** (class default) | **0.90** |
| Human-review band | 0.60–0.85 (governance) | not given |
| Confidence formula | Live: `0.6·ml + 0.25·name + 0.15·table`, name-only capped at 0.6. Governance (unused): `0.4·name_similarity + 0.3·data_similarity + 0.2·context_match + 0.1·type_compatibility` | Plan formula is in the missing spec |
| Governance wiring | `GovernanceService` reads keys (`name_similarity`, `data_similarity`, `context_match`, `type_compatibility`) that `score_candidates` **never produces**, so it would score everything 0 → REJECTED | — |

**Proposal:** treat the live `match_score` as the confidence. Read the thresholds from
`configs/thresholds.yaml` (`mapping.auto_approve: 0.90`). Keep the weights (0.6/0.25/0.15)
and the 0.6 cap in `configs/mapping.yaml` with the current values. Don't port `governance/`.
Consequence to be aware of: **name-only matches (no sample data) can never be auto-approved**
because of the 0.6 cap. On the sample, only about 1 in 4 rank-1 mappings reaches 0.90 even
with data, so most mappings will go to review.

### 3.10 Gaps compared with the plan
- No canonical schema concept. It maps source → target table set directly. Phase 4 needs
  "map to canonical", which this can do by treating the canonical schema as the target.
- No semantic or embedding signal (`semantic_score = fuzzy`, a placeholder). No synonyms in the live path.
- No transformation or type-cast proposals (column→column only). No 1:N or N:1 mappings,
  and no join-key or relationship detection in the live path.
- Each source column is scored on its own: two source columns can both pick the same target column.
- No reconciliation (row counts) and no pipeline runner. These are platform-side (Phase 4).
- No tests, no labelled evaluation set.

### 3.11 Existing tests
None. `benchmarks/` measure speed, not correctness.

---

## 4. Proposed repository layout

Repo root = `E:\LR 1\Col_Pro` (see question Q2).

```
Col_Pro/                          (EDAIP v2)
  frontend/                       Next.js 15 App Router, TS, Tailwind, shadcn/ui
    src/app/(shell)/<tab>/page.tsx  one route per sidebar tab (16)
    src/app/design-system/        token/component showcase (approval gate before screens)
    src/lib/api/                  generated client (openapi-typescript + openapi-fetch)
    src/styles/tokens.css         design tokens (light/dark CSS variables)
  backend/
    app/
      api/v1/                     routers: health, datasets, ingestion, reviews, audit, ...
      core/                       settings (pydantic-settings), logging, security (Fernet), db
      models/                     SQLAlchemy models
      schemas/                    Pydantic I/O models
      repositories/               DB + object-store access
      services/                   ingestion, review, audit, dq (adapter), mapping (adapter), cleaning
      workers/                    RQ jobs (Redis)
    alembic/                      migrations
    pyproject.toml                pinned via uv.lock
  packages/
    data_quality/edaip_dq/        copied from DQ_Validator (see 5.1); no UI, no file I/O
    mapping/edaip_mapping/        copied from IMAP-clean (see 5.2) + models/ (pickle + sha256)
    ingestion/ ocr/ conversion/ warehouse_loaders/ reports/ chatbot/   (empty stubs until their phase)
  configs/                        sources.yaml, dq_rules.yaml, mapping.yaml, thresholds.yaml, pipelines/
  infrastructure/
    docker-compose.yml            postgres, minio, redis, backend, worker, frontend (ollama: profile "llm")
    docker/backend.Dockerfile, frontend.Dockerfile
  tests/
    unit/ integration/ e2e/
    characterisation/dq/  characterisation/mapping/   golden files + fixtures (fake data only)
  docs/  INTEGRATION_NOTES.md, PROVENANCE.md, TASKS.md, (plan + spec once supplied)
  .github/workflows/ci.yml        ruff, mypy (backend), pytest, eslint, tsc, vitest
  CLAUDE.md
  .env.example                    names only, no values
```

Choices and reasons:
- **Python 3.12** for everything, because the IMAP pickle needs NumPy 2.5, and that needs 3.12.
  One `uv` workspace with **pinned** versions (`uv.lock`): numpy 2.5.5, pandas 3.1.2
  (with the DQ fix, 2.7), scikit-learn 1.9.1, scipy 1.18.1.
- **RQ + Redis** for background jobs: simpler than Celery and works on Windows via Docker.
- **SQLAlchemy 2 + Alembic** for migrations. The platform DB is PostgreSQL (one database,
  schemas `meta`, `review`, `audit`, `gold`).
- Bronze and Silver files go to **MinIO** (S3 API). Gold tables go to PostgreSQL schema
  `gold`, because the dashboard, reports and chatbot read Gold through SQL.
- No Streamlit is copied. The originals stay in `E:\LR 1` as the "legacy demo".

---

## 5. Adapter design

The backend never imports package internals. It goes through one small interface per package.
Packages take and return DataFrames and dataclasses, do **no I/O and no DB access**, and
read no environment variables.

### 5.1 Data quality (`packages/data_quality/edaip_dq`)

```
edaip_dq/
  cleaning_rules.py      <- DQ_Validator/rules_engine/default_cleaning.py (verbatim + 2 dtype fixes)
  assessment.py          <- detect_violations, _apply_assessment_rules, _heuristic_check, profile (non-LLM)
  cleaning_proposal.py   <- perform_cleansing (minus file writes), _collect_cell_changes, _apply_custom_rules, _run_transform
  rule_code.py           <- _compile_lambda, _SAFE_BUILTINS, _FORBIDDEN_CODE, LLM prompt builders
  llm.py                 <- llm/llm_client.py (no import-time dotenv; config injected; Ollama default)
  types.py               DQReport, Violation, RuleResult, CellChange, RowDrop, CleaningProposal
```

```python
class DQService(Protocol):                      # backend/app/services/dq.py
    def assess(self, version: DatasetVersionRef, settings: AssessmentSettings) -> DQReport: ...
    def propose_cleaning(self, version: DatasetVersionRef, ruleset: CleaningRuleset) -> CleaningProposal: ...

class CleaningService(Protocol):                # platform-owned, not in the package
    def apply(self, version: DatasetVersionRef, approved: list[ReviewItemId]) -> DatasetVersionRef: ...
```
- `assess` loads the DataFrame from Bronze/Silver through a repository and calls the
  package. The package only reads its input. A unit test asserts the input DataFrame is
  unchanged (hash before and after).
- `propose_cleaning` returns cell changes and row drops. Each one becomes a `review_item`
  (grouped by column+rule, with per-row detail). Nothing is written to data.
- `CleaningService.apply` refuses to run while any review item for that version is pending.
  It applies only approved items (with edited final values) and writes a **new Silver
  version** (Parquet in MinIO + a `dataset_version` row). Rollback = point "current" at an
  earlier version, since versions are never deleted.
- LLM-written rule code (`rule_code.py`) runs only in the **worker**, in a separate
  subprocess with a timeout and no network. Its results are always proposals. It is off
  unless Ollama is configured.

### 5.2 Mapping (`packages/mapping/edaip_mapping`)

```
edaip_mapping/
  text_sim.py  profiler.py  features.py  scoring.py (<- mapping_service.py)   verbatim
  typing.py            <- read_csv_as_text, frames_from_csv_text, infer_pg_type, _coerce (moved out of neon_dataset.py)
  model_store.py       <- ModelRegistry/load_active_model, pathlib paths, sha256 check
  models/schema_mapper_20261204_061735.pkl  + model_registry.json + SHA256SUMS
  types.py             MappingProposal, CandidateScore
```

```python
class MappingService(Protocol):
    def propose(self, source: SchemaSample, target: SchemaSample, settings: MappingSettings) -> list[MappingProposal]: ...
# MappingProposal: source_table, source_column, target_table, target_column, confidence (= match_score),
#                  breakdown {ml, name, table}, evidence, alternates (rank 2..K)
```
Routing: `confidence >= thresholds.mapping.auto_approve` (0.90) → a review_item with status
`auto_approved` by rule `mapping.auto_approve@0.90`. It is still logged and can be
reopened. Anything else → `pending`.

### 5.3 Shared review queue and audit log (platform)
- `review_item`: id, gate (G1–G10), stage, dataset_version_id, kind, payload (JSON),
  confidence, risk (low/high), status (pending/approved/rejected/auto_approved/superseded),
  proposed_by (rule id or model + version), decided_by, reason, timestamps.
- `audit_event`: append-only. The DB role has INSERT/SELECT only and a trigger blocks
  UPDATE/DELETE. Each row stores a hash chain (`prev_hash`). Secrets are never written;
  payloads go through a redaction filter.
- Credentials (warehouse connections, later) are encrypted with Fernet. The key comes from
  an env var / Docker secret and is never logged.

---

## 6. Task list: Phases 0 and 1

Each task = one small commit, run with tests. Characterisation work starts in Phase 0
because it doesn't depend on the platform.

### Phase 0: skeleton
1. `git init`, `.gitignore`, `.env.example`, `CLAUDE.md`, `docs/TASKS.md`, `docs/PROVENANCE.md`.
2. `uv` workspace with Python 3.12 and pinned dependencies. Ruff and mypy config.
3. Backend: FastAPI app factory, `/api/v1/health` (checks DB, MinIO, Redis), settings, structured logging with a redaction filter.
4. PostgreSQL + Alembic baseline: `dataset`, `dataset_version`, `source`, `review_item`, `audit_event` (append-only trigger + hash chain).
5. Review and audit services + API (list/approve/reject, typed reason for high-risk items). Unit tests: a rejected item is never applied; audit rows can't be updated.
6. `infrastructure/docker-compose.yml`: postgres 16, minio, redis 7, backend, worker, frontend. Healthchecks. Ollama under an optional `llm` profile. Named volumes. **Verify `docker compose up` on Windows.**
7. Frontend: Next.js shell, design tokens (light/dark, system default, remembered toggle), Inter, sidebar with 16 tabs (unbuilt ones greyed out and labelled "Planned"), top bar (dataset, stage, pending-review count), Review Center link on every page.
8. **Design-system page** (`/design-system`): tokens, buttons, cards, table (virtualised, density toggle), badges with icon+label, chart styles, empty/loading/error states. **Stop for your approval** before building more screens.
9. OpenAPI → TypeScript client generation script plus a CI check that it is up to date.
10. CI (GitHub Actions): ruff, mypy, pytest, eslint, `tsc --noEmit`, vitest, Playwright smoke test (every route returns 200).
11. **Characterisation, DQ:** fake fixtures (messy CSV, XLSX, rules JSON). Run the *original* code (copy, pandas 2.2.3, LLM off) to produce golden outputs. Normalise timestamps and paths.
12. **Characterisation, mapping:** 3–4 table pairs from IMAP's sample data. Golden `score_candidates` output from the original code (Py 3.12, sklearn 1.9.1). Float tolerance 1e-9.
13. Copy the DQ core into `packages/data_quality` (record provenance with original path + git commit `10020a7` + SHA-256 per file). Apply the small changes in 5.1 and the pandas fix. Golden tests stay green on pandas 3.1.2.
14. Copy the IMAP core into `packages/mapping` (provenance: commit `c311dfa`). Extract typing helpers, fix registry paths. Golden tests green on Windows and in the Linux container.
15. `DQService` / `MappingService` adapters + unit tests (input unchanged; proposals → review items with thresholds from YAML).
16. `configs/thresholds.yaml`, `dq_rules.yaml` (type-detection thresholds, null tokens), `mapping.yaml` (weights, cap, top_k), with schema validation at startup.

Acceptance: every route loads, `docker compose up` works on Windows, CI is green. I'll show you a summary.

### Phase 1: topic planning, ingestion to Bronze, OCR (plan stages 1–3, gates G1–G3)

Revised 2026-12-08 against the official plan (`docs/EDAIP_v2_Project_Plan.md` §4, §7, §8.1–8.3).
Branch `phase-1`. Gates follow plan §7 (`configs/gates.yaml`). One task = one commit.

0. Align: plan saved, `gates.yaml` rewritten from plan §7 (with `auto_approve: never|rule|n/a`,
   all ten gates required), queue confirmed. **Stop for approval.**
1. Migration: `topic_request`, `source` (credentials Fernet-encrypted), `ingestion_run`, `bronze_object`
   (unique sha256, `pii_flags`, `excluded` flag), `ocr_document`, `ocr_field` (original value never
   overwritten; corrections are new values + G3 approval).
2. Bronze repository (MinIO bucket `bronze`): key `bronze/<source_id>/<sha256>.<ext>`, write-once; duplicate
   content links to the existing object + audit event. OCR output at `<sha256>.ocr.json` beside it. No code
   path deletes or overwrites Bronze (test).
3. Stage 1 topic planner: `POST /api/v1/topics`. LLM (if `GROQ_API_KEY` set) returns strict JSON
   (`search_terms`, `source_types`, `candidate_columns`), validated by Pydantic, one retry, then a
   deterministic keyword fallback. A deterministic matcher maps the plan onto **known connectors only**.
   Topic text goes in the user message only. One G1 item (never auto-approved); connectors run only after
   `review.require_approved()`.
4. Stage 2 connectors in `packages/ingestion` (`test_connection`, `discover_schema`, `extract`): upload
   (CSV with encoding/delimiter sniffing, XLSX/XLS all sheets, JSON/JSONL, Parquet, PDF, PNG/JPG/TIFF;
   magic-byte type check, size limit), SQL (PostgreSQL/MySQL, read-only, row limit, query recorded,
   session-only credentials), **one** open-web connector (World Bank API or Wikipedia/Wikidata), and a
   polite fetch helper (robots.txt cached, per-host rate limit from `configs/collection.yaml`, generic
   User-Agent, timeouts, size caps, licence/terms recorded, forbidden sources skipped). Jobs on the existing
   worker. PII detection sets `pii_flags`. G2 item per run, rule-approved only within limits and with no
   PII; "drop" = exclude flag, Bronze object stays. Images and scanned PDFs are queued for OCR.
5. Stage 3 OCR in `packages/ocr`: PaddleOCR primary, Tesseract fallback, both optional imports ("OCR
   unavailable" if neither). Born-digital PDFs use the text layer, no OCR. Preprocessing steps recorded.
   Fields ≥ `thresholds.ocr.auto_approve` (0.80) are rule-approved (`rule:ocr_threshold`), the rest go to a
   G3 item per document. Tesseract + language data added to the backend/worker image; size increase noted.
6. API + OpenAPI client; Discover, Ingest and OCR workspaces wired to the live API (demo mode kept); OCR
   viewer with bounding boxes and inline correction.
7. Tests (fake/public data): unit tests as listed in the Phase 1 brief; integration: Bronze byte-identical
   on re-ingest (key, ETag, no new object), no collection before G1, rejected G1/G3 changes nothing and is
   audited, Bronze checksums unchanged after OCR, OCR on a Pillow-generated fake invoice.

Acceptance: topic → G1 → one web connector + own CSV/XLSX + a scanned image → G2 → G3 corrections; all in
Bronze, unchanged and audited. TASKS.md, CLAUDE.md, PROVENANCE.md updated. Summary to you.

---

## 7. Open questions

Q1–Q4 block me. For Q5–Q8 I'll use the default shown if I don't hear back.

1. ✅ **Resolved 2026-12-08 (plan part):** the plan is in `docs/EDAIP_v2_Project_Plan.md`; gates
   G1–G10 now follow its §7. Still missing: the specification PDF, for the DQ score formula, the mapping
   confidence formula and the canonical schema (the plan defines none of these exactly).
   *Original question:* **Plan and spec are missing.** Please put the plan document and the specification PDF in
   `E:\LR 1\Col_Pro\docs\` (or give me their path). I need them for the G1–G10 definitions,
   the DQ score formula, the mapping confidence formula and the canonical schema. Until then,
   everything above is based on the brief.
2. **Repo root:** use `E:\LR 1\Col_Pro` itself as the EDAIP repository (`git init` there)?
   *Default: yes.*
3. **DQ baseline:** OK to capture the "original output" under **pandas 2.2.3** (the behaviour
   the README describes), then fix the 4 `dtype == object` checks so the package gives the
   same output on pandas 3? The alternative is to reproduce today's pandas-3 behaviour
   (almost no cleaning), which I think is a bug. *Default: pandas 2.2.3 baseline + fix.*
4. **Mapping baseline:** reproduce the current `score_candidates` + active model output, and
   not `outputs/verified_mappings.csv`? That CSV came from an older agent pipeline that
   needs Neon and can't be regenerated. *Default: yes.*
5. **Mapping thresholds:** use the live `match_score` as confidence with auto-approve at
   0.90 from YAML, and drop the unconnected `governance/` module (0.85/0.60, different
   formula)? Expect most mappings to go to review. *Default: yes.*
6. **LLM-written rule code:** keep it (Ollama only, isolated subprocess, results always go
   to review), or switch to the LLM picking from a fixed list of allowed transformations?
   *Default: keep, isolated, off unless Ollama is running.*
7. **Neon:** the platform uses its own local PostgreSQL. No Neon storage is carried over.
   *Default: yes.* Separately, **please rotate the Neon password** found in DQ_Validator's
   source and git history (2.8).
8. **IMAP sample data** (`data/source`, `data/target`, insurance tables): is it fully
   synthetic? If yes, I'll use a small subset as test fixtures. If not, I'll generate fake
   look-alike tables instead. *Default: generate fake tables.*
