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
| `assessment_first_pipeline.py` | `343c940a41154a8a1325e13bfcf6e1b6efd44e2394e2a72d4621a0913a7969cc` |
| `default_cleaning.py` | `1834037183a2a7fbcd5867c89da6626ff5037720d62c04a8c71803121209ff9c` |
| `llm_client.py` | `08c761c4b35887c1a7aefcddb43ef7e74b18dce248132d46cd678f545eb8313d` |

## IMAP-clean → `packages/mapping/`

Not copied yet (Phase 0 tasks 12 and 14).
