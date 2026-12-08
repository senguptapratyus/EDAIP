# DQ_Validator and IMAP: audit of hardcoded values

Status: **Step 0 draft, for approval.** No production code was changed to produce this document.

Scope: the working trees of `E:\LR 1\DQ_Validator` and `E:\LR 1\IMAP-clean` on 2026-12-08, read-only.
`.env` files were never opened. Lines that looked like credentials are shown as `[REDACTED]`.

How it was done:

1. `scripts/audit_scan.py` parses every `.py` file with Python's `ast` module and every YAML, TOML
   and SQL file line by line. It records every numeric literal (except 0, 1, -1 and booleans),
   every literal list of 3+ strings (keyword and synonym lists), and every dict of weights.
   That found **657 hits in 80 of the 134 files scanned**, all listed with file and line in
   [Appendix A](#appendix-a-every-literal-found-by-the-scanner).
2. I read every file on the scoring and decision path line by line (listed below), and used the
   scanner output for the rest (dashboards, scripts, HTTP handlers, the legacy agentic pipeline).
3. Every hit that changes **a score, a threshold, a routing decision or what counts as a match**
   is listed in sections 2 and 3 below. Hits that only affect layout, logging, HTTP status codes,
   ports or file formatting are left in the appendix and classed in section 4.

Read line by line: IMAP `src/features.py`, `src/mapping_service.py`, `src/utils/text_sim.py`,
`src/profiler.py`, `src/models.py`, `src/train.py`, `src/agent.py`, `src/predict.py`,
`src/pre_features.py`, `src/pretrain.py`, `synonyms.py`, `config.py`, `configs/config.yaml`,
`configs/neon_training.yaml`, `governance/*.py`, `training/*.py`. DQ `assessment_first_pipeline.py`,
`rules_engine/default_cleaning.py`, `deterministic_engine/assessment_engine.py`,
`agents/threshold_gate_agent.py`, `config/*.yaml`, `data_io/correction_index.py`,
`data_io/learning_store.py`, and the decision parts of `agents/hitl_agent.py`,
`agents/dq_agentic_orchestrator.py`, `deterministic_engine/kpi_executor.py`.

Classes used below:

- **D** a decision value: changes a score, threshold, routing or match. Must leave the code.
- **V** a vocabulary: a keyword, synonym or token list that decides what something means. Must leave the code.
- **O** an operational value: sample sizes, seeds, timeouts, batch sizes. Affects results only
  through sampling or speed; moves to config, but is not a scoring weight.
- **X** exempt: a fact, a security allow/deny list, or presentation. Stays in code, named and documented.

"In EDAIP" means EDAIP copied that code (`packages/*/vendored`) or uses that setting. Everything
else is legacy, not used by EDAIP, and would not be ported.

---

## 1. Findings that change the brief's assumptions

1. **The DQ severity weights `critical=4, high=2, medium=1, low=0.5` do not exist anywhere** in
   DQ_Validator, IMAP-clean or EDAIP. The DQ code EDAIP uses (`assessment_first_pipeline.py`)
   computes **no quality score at all**: it labels each issue `HIGH`, `MEDIUM` or `LOW` with fixed
   cut-offs (section 3.1) and counts violations. The only score in DQ_Validator is in the legacy
   `deterministic_engine/assessment_engine.py` (fixed per-violation penalties ×2 and ×3 and an
   unweighted mean, section 3.3). The 87.4 quality score in the EDAIP UI is sample data.
   The plan therefore *introduces* severity weights as per-client config, seeded with your values.
2. **There is no DQ auto-approve threshold in the code EDAIP uses.** `config/agentic.yaml:28`
   has `high_confidence_auto_approve: 0.90`, but nothing reads it. Instead, the legacy pipeline
   **auto-approves without a person** at a hardcoded `confidence >= 0.85`
   (`agents/dq_agentic_orchestrator.py:365`, `cli.py:342`), invents a default confidence of `0.7`
   when the LLM omits one (`dq_agentic_orchestrator.py:345`), and skips review at `>= 0.99`
   (`agents/hitl_agent.py:71`). All of this breaks the review-gate rule. None of it is in EDAIP.
3. **IMAP's weights are not "0.7/0.3".** The live formula (copied into EDAIP) is
   `0.6·model + 0.25·name + 0.15·table`, with name-only matches multiplied by a cap of `0.6`
   (`src/mapping_service.py:164-169`). The name similarity inside it is itself a fixed blend
   `0.4·Levenshtein + 0.3·Jaccard + 0.3·character trigram cosine` (`src/utils/text_sim.py:54`).
   Four other fixed blends exist in legacy code (section 2.3).
4. **Today's mapping confidence has no ceiling.** If the model returns probability 1.0 and both
   names match exactly, `match_score` is exactly 1.0. Measured on 2026-12-08 with EDAIP's copy:
   a table scored against an identical copy of itself gave a best `match_score` of 0.9236 and a
   best model probability of 0.9585. It stayed below 1.0 only because the model's probability did.
5. **IMAP's model is learned, but not from reviewer decisions.** `training/train_from_neon.py`
   trains on *weak labels generated from column names* (name similarity > 0.7 inside the most
   similar table, `train_from_neon.py:99-146`), from IMAP's synthetic insurance tables. It never
   sees an approve or reject. The bundled model in EDAIP is that model.
6. **Promotion threshold mismatch.** `configs/neon_training.yaml:34` says `promote_min_auc: 0.7`,
   but the code default is `0.0` (`train_from_neon.py:187`), so a missing key promotes any model.
7. **Two features are scale-dependent.** `mean_diff` and `std_diff` (`src/features.py:93-94`) are
   raw absolute differences, so the same mismatch scores differently for amounts in cents and
   in thousands. A model trained on one client's data cannot be reused on another's.
8. **pandas 3 issue, same as the one fixed in DQ.** `src/features.py:97` and `:128` test
   `dtype == "object"`. With pandas 3, text columns are `str`, so `avg_strlen_diff` and the text
   branch of `pattern_score` are silently skipped. EDAIP's copy already notes this
   (`vendored/features.py:97`, "kept as-is") and left it on purpose, so scores stay identical to the
   bundled model's training. The plan replaces both features, which removes the problem.

---

## 2. IMAP-clean

### 2.1 Files in EDAIP

#### `src/features.py` (EDAIP copy: `packages/mapping/edaip_mapping/vendored/features.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 23 | `["int","decimal","numeric","float","double"]` | words that make a declared type "number" | V |
| 25 | `["char","varchar","text","string"]` | words that make a declared type "text" | V |
| 27 | `"date"`, `"time"` substrings | words that make a declared type "date" | V |
| 81, 82 | `200`, `random_state=42` | sample size and seed for value overlap and statistics | O |
| 86, 200 | Jaccard on sampled distinct values / top-20 values | `value_overlap`, `top_overlap` | D (formula) |
| 93, 94 | absolute mean and std differences | `mean_diff`, `std_diff`, scale-dependent (finding 7) | D (formula) |
| 97, 128 | `dtype == "object"` | text branch, skipped under pandas 3 (finding 8) | bug |
| 125 | `1e-5`, floor `1` | epsilon and denominator floor in `pattern_score` | D |
| 126 | `1.0 - (mean_diff + std_diff) / denom` | numeric `pattern_score` formula | D (formula) |
| 131, 132 | floor `1`; `1.0 - |Δlen| / denom` | text `pattern_score` formula | D (formula) |
| 164 | `1.0` / `0.0` | `name_exact_norm` indicator | X (indicator) |
| 174 | `1.0` / `0.0` | `dtype_compat` is all-or-nothing on the type family | D |
| 225 | `semantic_score = fuzzy` | "semantic" score is a copy of the name score | D (duplicate feature) |
| 251, 326, 327 | `sample_rows=1000`, `negative_ratio=3`, `random_state=42` | training sample size, negatives per positive, seed | O |
| 431 | `max(100, …//50)` | number of random negatives when there are no positives | O |
| 480-494 | fixed list of 13 feature names | the feature set | D (becomes a versioned feature set) |

#### `src/mapping_service.py` (EDAIP copy: `vendored/mapping_service.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 68 | `>= 0.6` | share of tables that must share a prefix (`LEG_`) for it to be ignored | D |
| 119 | `top_k=10` | target candidates scored per source column | O |
| 121 | `name_only_cap=0.6` | ceiling for matches without data | D |
| 164 | `{"ml": 0.6, "name": 0.25, "table": 0.15}` | the confidence formula's weights | **D** |
| 168 | `1e-9` | division guard | X (named constant) |
| 169 | `np.where(has_data, with_data, name_only)` | no upper clamp: confidence can reach 1.0 (finding 4) | **D** |

#### `src/utils/text_sim.py` (EDAIP copy: `vendored/text_sim.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 27-30 | empty vs empty = `1.0`, one empty = `0.0` | token Jaccard edge cases | X (definition) |
| 36, 40 | `n=3` | character n-gram size | D |
| 43-45 | empty vs empty = `1.0` | n-gram cosine edge case | X (definition) |
| 54 | `0.4·lev + 0.3·jaccard + 0.3·cosine` | the name-similarity blend | **D** |

#### `src/profiler.py` (EDAIP copy: `vendored/profiler.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 25 | `head(20)` | number of top values kept per column (feeds `top_overlap`) | O |
| 28 | `sample_rows=1000` | profiling sample | O |

#### `src/utils/io_utils.py` (EDAIP copy: `vendored/io_utils.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 34 | `nrows=500` | rows read per CSV by default | O |
| 73 | `("PRIMARY KEY","FOREIGN KEY","CONSTRAINT","UNIQUE")` | DDL lines that are not columns | X (SQL grammar) |

#### `configs/neon_training.yaml` (EDAIP's `configs/mapping.yaml` copies the `dashboard` part)

| Line | Key = value | What it controls | Class |
|---:|---|---|---|
| 24 | `label_similarity_threshold: 0.7` | weak-label rule: names above this count as matches | **D** |
| 25 | `min_table_similarity: 0.5` | weak-label rule: table names must be this similar | **D** |
| 27 | `exclude_name_features: true` | model trained without name features | D |
| 28 | `sample_rows: 1000` | rows per table | O |
| 29, 30, 31 | `negative_ratio: 3`, `test_size: 0.2`, `random_state: 42` | training set-up | O |
| 34 | `promote_min_auc: 0.7` | model promotion gate (finding 6) | **D** |
| 39 | `top_k: 10` | candidates per source column | O |
| 41-43 | `ml: 0.6`, `name: 0.25`, `table: 0.15` | confidence weights (same as 2.1 line 164) | **D** |
| 44 | `name_only_cap: 0.6` | name-only ceiling | **D** |
| 45 | `match_threshold: 0.7` | dashboard default threshold | D |
| 46 | `max_upload_rows: 1000` | rows used for scoring | O |

#### `training/train_from_neon.py` (produced EDAIP's bundled model; not copied)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 52 | `["fuzzy_name","name_exact_norm","semantic_score"]` | features removed before training | D |
| 92, 130 | `> threshold` on name similarity | weak positive labels (finding 5) | **D** |
| 135 | `< min_table_similarity` | weak labels skipped | D |
| 142 | `<= threshold` | hard negatives | D |
| 177-187 | defaults `1000, 3, 0.2, 42, 0.7, 0.5, 0.0` | fallbacks when YAML keys are missing; `0.0` contradicts YAML (finding 6) | D |
| 253 | `prob >= 0.5` | F1 cut-off in the evaluation | D (metric only) |
| 285 | `auc >= min_auc` | promotion rule | **D** |

#### `src/train.py` (`make_model`, used by `train_from_neon.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 34 | `RandomForestClassifier(n_estimators=300)` | model hyper-parameter | D |
| 35 | `HistGradientBoostingClassifier(max_iter=200)` | model hyper-parameter | D |
| 36 | `voting="soft"` (equal weights) | ensemble weighting | D |
| 51 | `sample_rows=1000` | training sample | O |
| 66 | `prob >= 0.5` | F1 cut-off | D (metric only) |

### 2.2 Model artifact

EDAIP ships IMAP's active model (`packages/mapping/edaip_mapping/models/`, a pickled
`StandardScaler` + soft-voting RandomForest/HistGradientBoosting). Its weights were learned from
IMAP's synthetic insurance tables with name-derived labels (finding 5). Because it is a pickle,
`edaip-mapping` pins numpy, pandas, scikit-learn and scipy to the versions it was saved with.

### 2.3 Legacy IMAP files (not in EDAIP)

| File:line | Value | What it controls | Class |
|---|---|---|---|
| `src/agent.py:17-25` | `combined 0.50, ml 0.40, fuzzy 0.20, tfidf 0.45, margin 0.08, token_overlap 0.25, top_k 3, sample 200` | verification-agent thresholds | D |
| `src/agent.py:238` | `0.4·ml + 0.2·fuzzy` | fallback score | D |
| `src/agent.py:287` | 5 incompatible type pairs (email/phone/numeric/date) | type-mismatch rejection | V |
| `src/agent.py:306` | `combined_threshold + 0.05` | rejection margin | D |
| `src/agent.py:141` | `len(v) <= 20` | "code-like" value | D |
| `src/agent.py:348` | `1.0 / 0.6 / 0.0` | type score | D |
| `src/agent.py:359, 362, 367` | `0.5·type + 0.3·overlap + 0.2·tfidf`, `+0.3` exact-name boost, accept `>= 0.5` | replacement search | D |
| `src/agent.py:109-112` | email, phone (6+ chars), date, numeric regexes | value-type inference | V |
| `src/agent.py:119, 183, 195, 343` | `random_state=1` | sampling seed | O |
| `src/predict.py:216-221` | `0.4·ml + 0.2·fuzzy + 0.2·semantic + 0.2·pattern` | an older confidence formula | D |
| `configs/config.yaml:220-253` | `negative_ratio 3, test_size 0.2, top_k 5, threshold 0.7, combined_min 0.70, ml_min 0.40, fuzzy_min 0.20, tfidf 0.45, margin 0.08, token_overlap_min 0.25` | settings for the above | D |
| `governance/confidence_scorer.py:4-9` | `name 0.4, data 0.3, context 0.2, type 0.1` | another confidence formula | D |
| `governance/review_policy.py:2-3` | `AUTO_APPROVE = 0.85`, `HUMAN_REVIEW = 0.60` | auto-approve and auto-**reject** thresholds | D |
| `governance/explanation_builder.py:6, 12` | `> 0.8`, `> 0.7` | explanation wording | D (text only) |
| `synonyms.py:35, 56` | `nrows=5`, `> 0.7` | synonym list generated from names | D |
| `ingestion/config_builder.py:12` | `"threshold": 0.6` | generated config | D |
| `ingestion/context/table_context.py:8-12` | `customer: [customer, party, insured]`, `billing: [bill, payment, invoice]` | business-domain synonyms | V |
| `config.py:40-45` | preferred connection-column names | metadata lookup | V |
| `config.py:139-145` | `3, 0.2, 42, 5` | generated config defaults | O |
| `src/pre_features.py:36-40` | equal mean of 3 name metrics | older name similarity | D |
| `src/pre_features.py:26, 78-79, 187` | char n-grams (2,3), `200`, `42`, `max(100, …//50)` | older features | D/O |
| `training/retrain_pipeline.py:23-24, 88` | `min_samples 500`, `min_positive_ratio 0.05`, metadata-only `> 0.8` | retrain gate | D |
| `training/model_evaluator.py:24-25` | `min_auc_improvement 0.01`, `min_ap_improvement 0.01` | promotion gate | D |
| `src/models.py:14-15` | `max_iter=300` | unused model bundle | D |
| `dashboard.py:32-37` | `1000, 10, 0.6, 0.7` | Streamlit defaults (fallbacks for the YAML) | D |
| `benchmarks/benchmark_outputs.py:67-97` | `0.8` everywhere | benchmark fixtures | X (test data) |

---

## 3. DQ_Validator

### 3.1 `assessment_first_pipeline.py` (EDAIP copy: `packages/data_quality/edaip_dq/vendored/assessment_first_pipeline.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 243 | `missing / total_rows > 0.1` → `HIGH`, else `MEDIUM` | severity of missing values | **D** |
| 244 | `MEDIUM` | severity of placeholder values | D |
| 250 | `HIGH` | severity of invalid dates | D |
| 253 | `MEDIUM` | severity of invalid emails | D |
| 255 | `7 <= digits <= 15` | valid phone length | D |
| 256 | `MEDIUM` | severity of invalid phones | D |
| 259 | `HIGH` | severity of non-numeric values in numeric columns | D |
| 267 | `LOW` | severity of case/spacing inconsistency | D |
| 271 | `len(non_null) >= 20` | minimum rows before a uniqueness check | **D** |
| 274 | `nunique / len >= 0.95` | what counts as a near-unique (key) column | **D** |
| 275 | `HIGH` | severity of duplicates in a key column | D |
| 280 | `MEDIUM` | severity of duplicate rows | D |
| 484 | `HIGH` | severity of every custom-rule failure | D |
| 517 | `null_percentage > 10` | "columns with issues" count in the report | D |
| 402 | `not null, not be null, not empty, not be empty, required, mandatory, missing` | phrases that mean "must not be empty" | V |
| 405 | `unique, duplicate` | phrases that mean "must be unique" | V |
| 408, 412, 414, 416 | `start with`, `email`, `numeric`/`number`, `date` | phrase → check fallback | V |
| 764 | `errors * 2 >= non-null` | LLM transform failing on ≥ 50% falls back to built-in | D |
| 792 | `batch_size=20` | rules per LLM call | O |
| 363, 801 | `[:6]` | sample values sent to the LLM | O |
| 305-322 | sandbox allow and deny lists | security | X (security) |
| 186, 198 | `100-…`, `[:200]` | prompt text and truncation | X (presentation) |

There is no overall quality score and no use of the severity labels in any calculation.

### 3.2 `rules_engine/default_cleaning.py` (EDAIP copy: `vendored/default_cleaning.py`)

| Line | Value | What it controls | Class |
|---:|---|---|---|
| 14-17 | 17 null tokens (`''`, `na`, `n/a`, `null`, `none`, `-`, `?`, `#n/a`, `unknown`, …) | what counts as missing | **V** |
| 18-20 | true tokens `yes, y, true, t, 1`; false tokens `no, n, false, f, 0` | boolean vocabulary | **V** |
| 25 | currency symbols `$ € £ ₹ ¥`, thousands `,`, `%`, brackets for negatives | number vocabulary | V |
| 27-28 | curly quotes, long dashes, NBSP, ellipsis → plain | punctuation map | V |
| 30 | `DETECT_THRESHOLD = 0.8` | share of values that must match for a column to be typed email, URL, phone, date | **D** |
| 31 | `NUMERIC_THRESHOLD = 0.8` | same for numeric | **D** |
| 42 | `n=1000`, `random_state=0` | type-detection sample and seed | O |
| 109 | `7 <= digits <= 15` | phone length | D |
| 120 | `formatted >= 0.3` | share of values with phone formatting | D |
| 130, 133 | `p > 12` | month cannot exceed 12 | X (calendar fact) |
| 148 | `>= 0.5` numeric share → not a date | date vs number | D |
| 160 | `len(values) < 5` | minimum values for "category" | D |
| 163 | `distinct <= max(20, 5% of values)` | what counts as a category | **D** |
| 170-172 | test order boolean → email → url → date → phone → numeric → category | type precedence | D (ordering) |
| 222 | `len(v) >= 2` | quotes wrap a value | X (definition) |
| 305 | `.10f` | decimal places kept when converting numbers | O |
| 335 | `%Y-%m-%d`, `%Y-%m-%d %H:%M:%S` | output date format | D (convention) |
| 469 | `places = 0` when no number given | "round" with no places | D |
| 477-508 | `upper, lower, title, capitali, proper case, digits only, special char, alphanumeric, email, phone, date, yyyy, numeric, number, trim, whitespace, spaces` | plain-English rule vocabulary | V |
| 493-494 | 6 date-pattern spellings → strftime | date-format vocabulary | V |

### 3.3 Legacy DQ files (not in EDAIP)

| File:line | Value | What it controls | Class |
|---|---|---|---|
| `deterministic_engine/assessment_engine.py:48, 61, 83` | `100 - min(n·2, 100)` | validity, consistency, accuracy score: 2 points per violation | D |
| `assessment_engine.py:72` | `100 - min(n·3, 100)` | uniqueness score: 3 points per violation | D |
| `assessment_engine.py:161` | unweighted mean of dimension scores | overall DQ score | D |
| `assessment_engine.py:179-186` | null→Critical, duplicate/date→High, range/regex→Medium, length→Low, else Medium | severity map | D |
| `assessment_engine.py:164, 196` | top 10 issues, top 20 columns | report | O |
| `deterministic_engine/kpi_executor.py:206-211` | 6 dimension names, equal weights `1/n` | overall score weights | D |
| `agents/dq_agentic_orchestrator.py:345` | default confidence `0.7` | invents a confidence (finding 2) | D |
| `agents/dq_agentic_orchestrator.py:365` | `>= 0.85` auto-approve, no person | **breaks the review rule** (finding 2) | D |
| `agents/dq_agentic_orchestrator.py:275, 296, 129` | `0.05`, first 100 issues, temperature `0.3` | remediation trigger, cap, LLM | D/O |
| `cli.py:342` | `>= 0.85` auto-approve | **breaks the review rule** | D |
| `cli.py:91, 104, 108-109, 202` | `0.3, 0.05, 100, 0.5, 0.05` | defaults | D/O |
| `agents/hitl_agent.py:59-60, 71` | batch `100`, `min_confidence 0.5`, skip review `>= 0.99` | review routing | D |
| `agents/threshold_gate_agent.py:25` | `affected / total >= threshold_pct` | remediation gate | D |
| `config/agentic.yaml:27-29, 34-35` | `0.05`, `0.90` (unused), `0.50`, batch `100`, `0.5` | thresholds | D |
| `config/local.yaml:21`, `hybrid.yaml:30`, `cloud.yaml:27` | `remediation_trigger_pct: 0.05` | remediation gate | D |
| `config/local.yaml:34-37`, `agentic.yaml:9-11` | temperature, timeouts, retries | LLM | O |
| `agents/llm_enhanced_profiler.py:100-243` | hardcoded insurance column names, valid statuses, numeric ranges (`Agent Commission %` 0-100), unique columns | dataset-specific rules | V/D |
| `llm_enhanced_profiler.py:190, 312, 352-363` | phone `>= 10` digits, premium between `0.001` and `0.1` of coverage, age `< 18` or `> 150` | dataset-specific rules | D |
| `llm_enhanced_profiler.py:442` | `100 - violations/rows·100` | quality score | D |
| `agents/standardization_rules.py:25-43, 80, 127-132, 203-254` | insurance column names, 8 date formats, US phone rules (10/11 digits), column-name keywords | dataset-specific rules | V/D |
| `agents/cleansing_rule_parser.py:67-` | 30 hardcoded Guidewire column names | dataset-specific | V |
| `agents/cleansing_rule_parser.py:265-292` | keyword lists for date, amount, category columns | V |
| `agents/cleansing_rule_parser.py:321-331` | remediation priorities 1-8, unknown `99` | ordering | D |
| `hitl_dashboard/dashboard.py:227, 432, 437, 541` | sample `50`, rejection alert `> 0.3`, escalation alert `> 0.2`, `> 3` violations | review UI | D |
| `rules_engine/fix_actions.py:146, 225` | phone `>= 10` digits, numeric range `0..99999999` | fixes | D |
| `deterministic_engine/dynamic_rule_executor.py:228`, `rules_parser.py:96-102` | date-format lists | V |
| `llm/llm_client.py:27-33, 64, 149-152` | timeouts `30`/`3`, temperature `0.1`, 21 "complex rule" keywords that decide whether to call the LLM, 429 back-off | LLM routing | O/V |

---

## 4. Hits that stay (class X and presentation)

Most of the 657 appendix rows are not decisions:

- HTTP status codes (`400`, `404`, `500`), ports (`8000`, `8502`, `5000`, `5432`), `indent=2`,
  log separators (`'='*60`), log rotation sizes, Streamlit column layouts, figure sizes, font sizes,
  `×100` for percentages, `/1024` for kilobytes, `/3600` for hours.
- Facts and definitions: months ≤ 12, `2**63-1` (Postgres BIGINT), identifier length limits
  (`neon_dataset.py:98-101`), empty-string similarity edge cases.
- Security lists: the code sandbox allow/deny lists (`assessment_first_pipeline.py:305-322`).
- Test fixtures and benchmark parameters.

These are listed in Appendix A for completeness. The plan gives each of them a name where it is a
bare literal in code that EDAIP keeps, but they do not move into the config tables.

## 5. EDAIP's own copies of these values

For completeness, the values EDAIP itself holds today (in YAML and pydantic defaults, read at startup):

| Where | Value |
|---|---|
| `configs/thresholds.yaml:9` and `backend/app/core/config_files.py:17` | mapping `auto_approve: 0.90` |
| `configs/thresholds.yaml:12` and `config_files.py:21` | OCR `auto_approve: 0.80` |
| `configs/thresholds.yaml:17, 19` | review `high_risk_reason_min_chars: 10`, `max_affected_rows_in_item: 200` |
| `configs/mapping.yaml` | `top_k 10`, weights `0.6/0.25/0.15`, `name_only_cap 0.6`, `max_rows 1000`, `alternates 3` |
| `backend/app/services/review.py:98` | auto-approval only for `risk == "low"` (high-risk items always go to a person) |

---

## Appendix A: every literal found by the scanner

Generated by `scripts/audit_scan.py` (copy in this repo) from the working trees of
`E:\LR 1\DQ_Validator` and `E:\LR 1\IMAP-clean` on 2026-12-08. Read-only; `.env` files were never
opened; any line that looked like a credential is shown as `[REDACTED]`.

Kinds: `number` is a numeric literal (0, 1, -1 and booleans are skipped). `percent-scale` is ×100
for display. `index` and `format/loop` are small indexes and `range()`/`round()`/`head()`
arguments. `string-list` is a literal list, set or tuple of 3+ strings (keyword and synonym lists).
`numeric-dict` is a dict with 2+ numeric values (weights, priorities). `dict-of-lists` is a dict of
string lists. `config-number` is a number in YAML or TOML.

"(in EDAIP)" marks files whose code EDAIP copied or whose settings EDAIP uses.


Total hits: **657**.


### A. DQ_Validator


#### `agents/accuracy_agent.py`: 1 hit(s), 14 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 7 | string-list | 5 items: regex, range, gte_field, lte_field, eq_month_diff | `SUPPORTED_CHECKS = [` |

#### `agents/cleansing_rule_parser.py`: 14 hit(s), 354 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 67 | string-list | 30 items: Policy Number, Policy Effective Date, Policy Expiry Date, Policy Term Type, Poli | `ACTUAL_COLUMNS = {` |
| 150 | string-list | 5 items: cde, fix_action, fix_parameters, priority, remediation_type | `return pd.DataFrame(columns=[` |
| 265 | string-list | 6 items: date, effective, expiry, birth, incorporation, dob | `keywords = ["date", "effective", "expiry", "birth", "incorporation", "dob"]` |
| 283 | string-list | 8 items: amount, limit, deductible, premium, commission, percent | `keywords = [` |
| 292 | string-list | 8 items: status, type, plan, indicator, flag, business | `keywords = [` |
| 321 | numeric-dict | 8 items: completeness, deduplication, validity, consistency, accuracy, integrity | `priorities = {` |
| 323 | number | 2 | `"deduplication": 2,     # Remove duplicates` |
| 324 | number | 3 | `"validity": 3,          # Fix format issues` |
| 325 | number | 4 | `"consistency": 4,       # Standardize` |
| 326 | number | 5 | `"accuracy": 5,          # Check accuracy` |
| 327 | number | 6 | `"integrity": 6,         # Validate relationships` |
| 328 | number | 7 | `"reasonableness": 7,    # Check ranges` |
| 329 | number | 8 | `"timeliness": 8,        # Check timing` |
| 331 | number | 99 | `return priorities.get(rem_type, 99)` |

#### `agents/consistency_agent.py`: 1 hit(s), 22 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 12 | string-list | 5 items: in_set, length_in, regex, gte_field, lte_field | `SUPPORTED_CHECKS = [` |

#### `agents/dq_agentic_orchestrator.py`: 6 hit(s), 471 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 129 | number | 0.3 | `temperature=self.config.get("llm", {}).get("temperature", 0.3)` |
| 275 | number | 0.05 | `threshold = self.config.get("thresholds", {}).get("remediation_trigger_pct", 0.05)` |
| 296 | number | 100 | `for issue in state.pre_remediation_assessment.detailed_issues[:100]:  # Limit for now` |
| 345 | number | 0.7 | `confidence=suggestion_data.get("confidence", 0.7),` |
| 350 | number | 200 | `logger.warning(f"Failed to parse LLM response as JSON: {response_text[:200]}")` |
| 365 | number | 0.85 | `if suggestion.confidence >= 0.85:` |

#### `agents/hitl_agent.py`: 8 hit(s), 308 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 59 | number | 100 | `batch_size: int = 100,` |
| 60 | number | 0.5 | `min_confidence: float = 0.5` |
| 71 | number | 0.99 | `if confidence >= 0.99:` |
| 163 | percent-scale | 100 | `"approval_rate": (approved / total * 100) if total > 0 else 0,` |
| 267 | number | 60 | `print(f"\n{'='*60}")` |
| 269 | number | 60 | `print(f"{'='*60}")` |
| 300 | number | 60 | `print(f"\n{'='*60}")` |
| 302 | number | 60 | `print(f"{'='*60}")` |

#### `agents/ingestion_agent.py`: 2 hit(s), 164 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 55 | string-list | 4 items: rule_id, dimension, check_type, cde | `if {"rule_id", "dimension", "check_type", "cde"}.issubset(df.columns):` |
| 133 | number | 12 | `return hashlib.md5(raw.encode()).hexdigest()[:12]` |

#### `agents/llm_enhanced_profiler.py`: 19 hit(s), 466 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 28 | number | 50 | `def analyze_comprehensive(self, df: pd.DataFrame, sample_size: int = 50) -> Dict[str, Any]:` |
| 46 | dict-of-lists | 6 items: completeness, validity, consistency, uniqueness, accuracy, semantic | `"violations": {` |
| 55 | numeric-dict | 4 items: critical, high, medium, low | `"severity_breakdown": {"critical": 0, "high": 0, "medium": 0, "low": 0},` |
| 100 | string-list | 9 items: Policy Number, Policy Effective Date, Policy Expiry Date, Policy Status, Customer | `required_columns = {` |
| 125 | string-list | 5 items: Policy Effective Date, Policy Expiry Date, Customer DOB, Endorsement Effective Da | `date_columns = {` |
| 151 | string-list | 6 items: Active, Bound, Expired, Submitted, Cancelled, Draft | `valid_statuses = {'Active', 'Bound', 'Expired', 'Submitted', 'Cancelled', 'Draft'}` |
| 190 | number | 10 | `if len(digits) < 10:` |
| 202 | dict-of-lists | 4 items: Premium Amount, Coverage Limit, Coverage Deductible, Agent Commission % | `numeric_ranges = {` |
| 206 | number | 100 | `'Agent Commission %': (0, 100)` |
| 243 | string-list | 4 items: Policy Number, Customer ID, National ID, Coverage ID | `unique_columns = {'Policy Number', 'Customer ID', 'National ID', 'Coverage ID'}` |
| 312 | number | 0.001 | `if coverage > 0 and (premium < coverage * 0.001 or premium > coverage * 0.1):` |
| 312 | number | 0.1 | `if coverage > 0 and (premium < coverage * 0.001 or premium > coverage * 0.1):` |
| 330 | string-list | 4 items: Annual, Monthly, Quarterly, Semi-Annual | `valid_terms = {'Annual', 'Monthly', 'Quarterly', 'Semi-Annual'}` |
| 352 | number | 365.25 | `age = (datetime.now() - dob).days / 365.25` |
| 353 | number | 18 | `if age < 18:` |
| 363 | number | 150 | `elif age > 150:` |
| 442 | number | 100 | `quality_score = max(0, 100 - (violation_count / len(df) * 100))` |
| 442 | percent-scale | 100 | `quality_score = max(0, 100 - (violation_count / len(df) * 100))` |
| 452 | string-list | 5 items: %m/%d/%Y, %d-%m-%Y, %Y-%m-%d, %m-%d-%Y, %d/%m/%Y | `formats = ['%m/%d/%Y', '%d-%m-%Y', '%Y-%m-%d', '%m-%d-%Y', '%d/%m/%Y']` |

#### `agents/profiling_orchestrator.py`: 3 hit(s), 256 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 41 | percent-scale | 100 | `"null_percentage": (series.isna().sum() / len(series) * 100) if len(series) > 0 else 0,` |
| 43 | percent-scale | 100 | `"unique_percentage": (series.nunique() / len(series) * 100) if len(series) > 0 else 0,` |
| 44 | format/loop | 5 | `"sample_values": series.dropna().head(5).tolist()` |

#### `agents/standardization_rules.py`: 23 hit(s), 351 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 23 | dict-of-lists | 5 items: date_columns, date_format, phone_columns, phone_format, country_code, email_colum | `self.rules = {` |
| 25 | string-list | 5 items: Policy Effective Date, Policy Expiry Date, Customer DOB, Endorsement Effective Da | `'date_columns': [` |
| 43 | string-list | 5 items: Policy Number, Customer ID, Coverage ID, Agent ID, National ID | `'id_columns': ['Policy Number', 'Customer ID', 'Coverage ID', 'Agent ID', 'National ID'],` |
| 80 | string-list | 8 items: %m/%d/%Y, %d-%m-%Y, %Y-%m-%d, %m-%d-%Y, %d/%m/%Y, %Y/%m/%d | `formats = [` |
| 127 | number | 10 | `if len(digits) == 10:` |
| 129 | number | 11 | `elif len(digits) == 11 and digits[0] == '1':` |
| 131 | number | 11 | `elif len(digits) > 11:` |
| 132 | number | 10 | `return f"+{digits[-10:]}"  # Take last 10 digits` |
| 203 | string-list | 4 items: date, dob, effective, expiry | `if any(x in lower_col for x in ['date', 'dob', 'effective', 'expiry']):` |
| 205 | string-list | 3 items: phone, mobile, telephone | `elif any(x in lower_col for x in ['phone', 'mobile', 'telephone']):` |
| 209 | string-list | 3 items: name, customer, agent | `elif any(x in lower_col for x in ['name', 'customer', 'agent']):` |
| 211 | string-list | 3 items: id, number, code | `elif any(x in lower_col for x in ['id', 'number', 'code']):` |
| 238 | string-list | 3 items: lowercase, lower case, to lower | `if any(word in rule_lower for word in ['lowercase', 'lower case', 'to lower']):` |
| 241 | string-list | 3 items: uppercase, upper case, to upper | `if any(word in rule_lower for word in ['uppercase', 'upper case', 'to upper']):` |
| 244 | string-list | 5 items: trim, strip, remove spaces, remove leading, remove trailing | `if any(word in rule_lower for word in ['trim', 'strip', 'remove spaces', 'remove leading', 'remove trailing']):` |
| 250 | string-list | 3 items: phone, e.164, format phone | `if any(word in rule_lower for word in ['phone', 'e.164', 'format phone']):` |
| 254 | string-list | 6 items: date, yyyy, format date, iso 8601, mm, dd | `if any(word in rule_lower for word in ['date', 'yyyy', 'format date', 'iso 8601', 'mm', 'dd']):` |
| 333 | number | 10 | `if len(digits) >= 10:` |
| 334 | number | 10 | `if len(digits) == 10:` |
| 335 | index | 3 | `result = f"({digits[:3]}){digits[3:6]}-{digits[6:]}"` |
| 335 | index | 3 | `result = f"({digits[:3]}){digits[3:6]}-{digits[6:]}"` |
| 335 | index | 6 | `result = f"({digits[:3]}){digits[3:6]}-{digits[6:]}"` |
| 335 | index | 6 | `result = f"({digits[:3]}){digits[3:6]}-{digits[6:]}"` |

#### `agents/timeliness_agent.py`: 1 hit(s), 21 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 12 | string-list | 4 items: date_format, range, lte_field, gte_field | `SUPPORTED_CHECKS = [` |

#### `assessment_first_pipeline.py` (in EDAIP): 51 hit(s), 878 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 73 | number | 80 | `logger.info("\n" + "="*80)` |
| 75 | number | 80 | `logger.info("="*80)` |
| 95 | index | 3 | `for i, (col, rule) in enumerate(list(user_rules.items())[:3]):` |
| 96 | number | 80 | `logger.info(f"    DEBUG: JSON Rule {i+1}: {col} = {rule[:80] if rule else '(empty)'}")` |
| 112 | number | 2 | `elif len(rules_df.columns) >= 2:` |
| 132 | number | 80 | `logger.info("\n" + "="*80)` |
| 134 | number | 80 | `logger.info("="*80)` |
| 154 | percent-scale | 100 | `'null_percentage': (self.df_original[col].isna().sum() / len(self.df_original)) * 100,` |
| 156 | format/loop | 3 | `'sample_values': self.df_original[col].dropna().head(3).tolist()` |
| 186 | number | 100 | `Non-null: {col_profile['non_null_count']} ({100-col_profile['null_percentage']:.1f}%)` |
| 198 | number | 200 | `return [f"{column}: {response.strip()[:200]}"]` |
| 205 | number | 80 | `logger.info("\n" + "="*80)` |
| 207 | number | 80 | `logger.info("="*80)` |
| 209 | dict-of-lists | 6 items: Completeness, Validity, Uniqueness, Consistency, Accuracy, Timeliness | `violations_by_dimension = {` |
| 229 | percent-scale | 100 | `'count': int(count), 'percentage': count / total_rows * 100,` |
| 243 | number | 0.1 | `add('Completeness', col, 'Missing Values', missing, 'HIGH' if missing / total_rows > 0.1 else 'MEDIUM')` |
| 255 | number | 7 | `bad = sum(1 for v in text if not 7 <= len(re.sub(r'\D', '', v)) <= 15)` |
| 255 | number | 15 | `bad = sum(1 for v in text if not 7 <= len(re.sub(r'\D', '', v)) <= 15)` |
| 271 | number | 20 | `if len(non_null) >= 20 and col_type not in ('date', 'boolean', 'category') \` |
| 271 | string-list | 3 items: date, boolean, category | `if len(non_null) >= 20 and col_type not in ('date', 'boolean', 'category') \` |
| 274 | number | 0.95 | `if 0 < dupes and non_null.nunique() / len(non_null) >= 0.95:` |
| 281 | percent-scale | 100 | `'count': duplicate_rows, 'percentage': duplicate_rows / total_rows * 100,` |
| 297 | index | 3 | `for v in violations[:3]:  # Show first 3` |
| 313 | string-list | 12 items: time, datetime, _strptime, calendar, locale, _locale | `_INTERNAL_IMPORTS = frozenset({'time', 'datetime', '_strptime', 'calendar', 'locale', '_locale',` |
| 321 | string-list | 14 items: __, import, open(, exec, eval, compile | `_FORBIDDEN_CODE = ('__', 'import', 'open(', 'exec', 'eval', 'compile', 'globals', 'locals',` |
| 352 | number | 80 | `raise ValueError(f"rejected code: {code[:80]}")` |
| 363 | index | 6 | `samples = [str(v) for v in series.dropna().unique()[:6]]` |
| 368 | number | 10 | `{chr(10).join(lines)}` |
| 400 | number | 40 | `spec = {'column': col, 'dimension': 'Validity', 'check_name': rule[:40],` |
| 402 | string-list | 7 items: not null, not be null, not empty, not be empty, required, mandatory | `if any(k in r for k in ('not null', 'not be null', 'not empty', 'not be empty', 'required', 'mandatory', 'missing')):` |
| 483 | number | 40 | `'type': f"Custom rule: {spec.get('check_name') or rule[:40]}",` |
| 486 | percent-scale | 100 | `'percentage': failures / max(len(series), 1) * 100,` |
| 490 | number | 60 | `logger.info(f"  • {col}: '{rule[:60]}' → {failures} violation(s) [{method}]")` |
| 496 | number | 80 | `logger.info("\n" + "="*80)` |
| 498 | number | 80 | `logger.info("="*80)` |
| 517 | number | 10 | `if c['null_percentage'] > 10]),` |
| 532 | number | 2 | `json.dump(report, f, indent=2, default=str)` |
| 555 | number | 100 | `text_report += f"\n  Non-null: {profile['non_null_count']} ({100-profile['null_percentage']:.1f}%)"` |
| 590 | number | 80 | `logger.info("\n" + "="*80)` |
| 594 | number | 80 | `logger.info("="*80)` |
| 610 | number | 80 | `logger.info("=" * 80)` |
| 612 | number | 80 | `logger.info("="*80)` |
| 682 | number | 2 | `}, f, indent=2, default=str)` |
| 709 | string-list | 5 items: source_row, column, original_value, proposed_value, rule | `return pd.DataFrame(columns=['source_row', 'column', 'original_value', 'proposed_value', 'rule'])` |
| 725 | number | 120 | `first_error = first_error or f"{type(exc).__name__}: {str(exc)[:120]}"` |
| 757 | number | 60 | `logger.warning(f"  ✗ {column}: could not interpret rule '{rule_text[:60]}'")` |
| 764 | number | 2 | `if errors and errors * 2 >= original_values.notna().sum() and fallback is not None:` |
| 792 | number | 20 | `def _llm_build_transformations(self, df, rules, batch_size=20):` |
| 801 | index | 6 | `samples = [str(v) for v in df[col].dropna().unique()[:6]]` |
| 806 | number | 10 | `{chr(10).join(lines)}` |
| 849 | string-list | 3 items: keep-first, keep-last, remove-all | `parser.add_argument('--dedup-method', default='keep-first', choices=['keep-first', 'keep-last', 'remove-all'])` |

#### `cli.py`: 32 hit(s), 543 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 41 | number | 80 | `logger.info("="*80)` |
| 43 | number | 80 | `logger.info("="*80)` |
| 46 | index | 8 | `self.run_id = str(uuid.uuid4())[:8]` |
| 91 | number | 0.3 | `"temperature": 0.3` |
| 104 | number | 0.05 | `"remediation_trigger_pct": 0.05` |
| 106 | numeric-dict | 2 items: hitl_enabled, batch_size, min_confidence | `"processing": {` |
| 108 | number | 100 | `"batch_size": 100,` |
| 109 | number | 0.5 | `"min_confidence": 0.5` |
| 185 | number | 60 | `logger.info("\n" + "="*60)` |
| 187 | number | 60 | `logger.info("="*60)` |
| 202 | number | 0.05 | `threshold = self.config.get("thresholds", {}).get("remediation_trigger_pct", 0.05)` |
| 213 | number | 60 | `logger.info("\n" + "="*60)` |
| 215 | number | 60 | `logger.info("="*60)` |
| 221 | number | 60 | `logger.info("\n" + "="*60)` |
| 223 | number | 60 | `logger.info("="*60)` |
| 233 | number | 60 | `logger.info("\n" + "="*60)` |
| 235 | number | 60 | `logger.info("="*60)` |
| 241 | number | 60 | `logger.info("\n" + "="*60)` |
| 243 | number | 60 | `logger.info("="*60)` |
| 261 | number | 60 | `logger.info("\n" + "="*60)` |
| 263 | number | 60 | `logger.info("="*60)` |
| 331 | number | 100 | `[v.__dict__ if hasattr(v, '__dict__') else v for v in violations[:100]]` |
| 342 | number | 0.85 | `if item.confidence >= 0.85:` |
| 457 | number | 60 | `print(f"\n{'='*60}")` |
| 459 | number | 60 | `print(f"{'='*60}")` |
| 467 | index | 5 | `for issue in assessment.get("top_issues", [])[:5]:` |
| 473 | number | 60 | `print(f"\n{'='*60}")` |
| 475 | number | 60 | `print(f"{'='*60}")` |
| 495 | string-list | 3 items: local, hybrid, cloud | `choices=["local", "hybrid", "cloud"],` |
| 530 | number | 60 | `print("\n" + "="*60)` |
| 532 | number | 60 | `print("="*60)` |
| 538 | number | 2 | `}, indent=2))` |

#### `config/agentic.yaml`: 10 hit(s), 65 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 7 | config-number | ['11434'] | `ollama_url: "http://localhost:11434"` |
| 9 | config-number | ['0.3'] | `temperature: 0.3` |
| 10 | config-number | ['2'] | `max_retries: 2` |
| 11 | config-number | ['30'] | `timeout_seconds: 30` |
| 27 | config-number | ['0.05'] | `remediation_trigger_pct: 0.05` |
| 28 | config-number | ['0.90'] | `high_confidence_auto_approve: 0.90` |
| 29 | config-number | ['0.50'] | `min_hitl_review_confidence: 0.50` |
| 34 | config-number | ['100'] | `batch_size: 100` |
| 35 | config-number | ['0.5'] | `min_confidence: 0.5` |
| 58 | config-number | ['2'] | `max_llm_attempts: 2` |

#### `config/cloud.yaml`: 2 hit(s), 36 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 27 | config-number | ['0.05'] | `remediation_trigger_pct: 0.05` |
| 31 | config-number | ['4'] | `model: gpt-4-turbo` |

#### `config/hybrid.yaml`: 2 hit(s), 39 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 30 | config-number | ['0.05'] | `remediation_trigger_pct: 0.05` |
| 34 | config-number | ['4'] | `model: gpt-4-mini` |

#### `config/local.yaml`: 5 hit(s), 40 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 21 | config-number | ['0.05'] | `remediation_trigger_pct: 0.05` |
| 34 | config-number | ['0.1'] | `temperature: 0.1` |
| 35 | config-number | ['45'] | `timeout: 45` |
| 36 | config-number | ['20'] | `fast_timeout: 20` |
| 37 | config-number | ['3'] | `max_attempts: 3` |

#### `config_validator.py`: 3 hit(s), 114 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 30 | string-list | 4 items: mode, paths, thresholds, output_dir | `required_keys = ["mode", "paths", "thresholds", "output_dir"]` |
| 38 | string-list | 3 items: local, hybrid, cloud | `valid_modes = ["local", "hybrid", "cloud"]` |
| 49 | string-list | 4 items: sample_data, dq_rules, cleansing_rules, kpis | `required_paths = ["sample_data", "dq_rules", "cleansing_rules", "kpis"]` |

#### `dashboard_final.py`: 52 hit(s), 1334 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 177 | number | 2 | `json.dump(rules, f, indent=2, ensure_ascii=False)` |
| 229 | string-list | 4 items: dataset_id, assessment_id, preview_id, upload_neon_error | `for _key in ('dataset_id', 'assessment_id', 'preview_id', 'upload_neon_error'):` |
| 278 | string-list | 3 items: rule_, inline_clean_rule_, assessment_rules_ | `widget_prefixes = ("rule_", "inline_clean_rule_", "assessment_rules_")` |
| 348 | string-list | 5 items: source_row, column, original_value, proposed_value, rule | `columns=['source_row', 'column', 'original_value', 'proposed_value', 'rule'])` |
| 448 | number | 30 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 449 | number | 20 | `def cached_recent_audits(limit=20):` |
| 453 | number | 30 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 467 | string-list | 7 items: 1. Overview, 2. Run Assessment, 3. Assessment Report, 4. Define Cleansing Rules,  | `tabs = st.tabs([` |
| 492 | string-list | 3 items: csv, xlsx, xls | `type=["csv", "xlsx", "xls"],` |
| 516 | number | 4 | `col1, col2, col3, col4 = st.columns(4)` |
| 525 | number | 1024 | `st.metric("Data Size", f"{original_df.memory_usage(deep=True).sum() / 1024:.1f} KB")` |
| 529 | format/loop | 20 | `st.dataframe(original_df.head(20), use_container_width=True)` |
| 579 | number | 2 | `col_type, col_file = st.columns(2)` |
| 585 | number | 180 | `height=180,` |
| 618 | number | 2 | `elif len(df_rules.columns) >= 2:` |
| 668 | number | 300 | `proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300,` |
| 692 | index | 2 | `with tabs[2]:` |
| 710 | number | 3 | `col1, col2, col3 = st.columns(3)` |
| 727 | number | 2 | `col1, col2 = st.columns([2, 3])` |
| 727 | number | 3 | `col1, col2 = st.columns([2, 3])` |
| 732 | index | 3 | `for viol in violations[:3]:  # Show first 3` |
| 760 | number | 100 | `'Non-null %': f"{100 - profile.get('null_percentage', 0):.1f}%",` |
| 762 | index | 2 | `'Sample': ', '.join(str(v) for v in profile.get('sample_values', [])[:2])` |
| 814 | number | 2 | `data=json.dumps(report, indent=2, default=str),` |
| 825 | index | 3 | `with tabs[3]:` |
| 848 | number | 2 | `col1, col2 = st.columns(2)` |
| 901 | number | 2 | `left, right = st.columns([2, 3])` |
| 901 | number | 3 | `left, right = st.columns([2, 3])` |
| 904 | format/loop | 3 | `for v in original_df[col].dropna().head(3).astype(str).tolist():` |
| 905 | number | 50 | `st.write(f"• {v[:50]}")` |
| 916 | number | 3 | `left, right = st.columns([3, 1])` |
| 933 | index | 4 | `with tabs[4]:` |
| 968 | string-list | 4 items: Default cleaning rules (recommended), My rules from Tab 4, New custom rules for t | `[` |
| 1018 | string-list | 3 items: Keep first occurrence, Keep last occurrence, Remove all duplicates | `["Keep first occurrence", "Keep last occurrence", "Remove all duplicates"],` |
| 1036 | number | 600 | `proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, encoding='utf-8',` |
| 1063 | number | 3 | `c1, c2, c3 = st.columns(3)` |
| 1087 | number | 3000 | `st.code(proc.stderr[-3000:])` |
| 1093 | index | 5 | `with tabs[5]:` |
| 1127 | number | 4 | `c1, c2, c3, c4 = st.columns(4)` |
| 1150 | string-list | 4 items: Column, Rule, Changes, Example | `disabled=['Column', 'Rule', 'Changes', 'Example'],` |
| 1162 | number | 2000 | `max_rows = 2000` |
| 1180 | string-list | 4 items: Row, Original, Proposed, Rule | `disabled=['Row', 'Original', 'Proposed', 'Rule'],` |
| 1219 | number | 5 | `c1, c2, c3, c4, c5 = st.columns(5)` |
| 1226 | format/loop | 50 | `st.dataframe(final_df.head(50), use_container_width=True)` |
| 1236 | number | 2 | `b1, b2 = st.columns(2)` |
| 1278 | number | 20 | `history = cached_recent_audits(20)` |
| 1293 | index | 6 | `with tabs[6]:` |
| 1302 | number | 3 | `col1, col2, col3 = st.columns(3)` |
| 1309 | format/loop | 20 | `st.dataframe(cleaned_df.head(20), use_container_width=True)` |
| 1318 | number | 2 | `col1, col2 = st.columns(2)` |
| 1321 | format/loop | 10 | `st.dataframe(original_df[[column_to_compare]].head(10), use_container_width=True)` |
| 1324 | format/loop | 10 | `st.dataframe(cleaned_df[[column_to_compare]].head(10), use_container_width=True)` |

#### `data_io/db_helpers.py`: 2 hit(s), 78 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 21 | number | 5 | `conn = psycopg2.connect(DB_CONNECTION_STRING, connect_timeout=5)` |
| 60 | number | 1000 | `def read_sample_policy_data(limit: int = 1000) -> pd.DataFrame:` |

#### `data_io/local_store.py`: 1 hit(s), 119 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 81 | number | 2 | `json.dump(candidate, memory_file, indent=2, default=self._json_default)` |

#### `data_io/neon_store.py`: 8 hit(s), 386 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 139 | string-list | 34 items: run_id, decision, reviewer, review_comment, source_file_name, source_file_sha256 | `RUN_COLUMNS = [` |
| 147 | string-list | 8 items: column_types, rules, rule_results, assessment_summary, columns, assessment_rules | `JSON_COLUMNS = {'column_types', 'rules', 'rule_results', 'assessment_summary', 'columns', 'assessment_rules',` |
| 149 | string-list | 8 items: change_type, source_row, column_name, original_value, proposed_value, final_value | `CHANGE_COLUMNS = ['change_type', 'source_row', 'column_name', 'original_value', 'proposed_value',` |
| 168 | number | 15 | `conn = psycopg2.connect(database_url(), connect_timeout=15)` |
| 229 | number | 20 | `for chunk in iter(lambda: f.read(1 << 20), b''):` |
| 320 | number | 2 | `json.dump(run, f, indent=2, default=str)` |
| 346 | number | 20 | `def recent_audits(limit=20):` |
| 370 | string-list | 7 items: dq_datasets, dq_dataset_rows, dq_assessments, dq_cleaning_previews, dq_audit_runs | `tables = ['dq_datasets', 'dq_dataset_rows', 'dq_assessments', 'dq_cleaning_previews',` |

#### `data_io/neondb_store.py`: 4 hit(s), 313 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 153 | number | 1000 | `page_size=1000,` |
| 256 | percent-scale | 100 | `improvement = ((after - before) / before * 100) if before > 0 else 0` |
| 273 | number | 10 | `def fetch_recent_assessments(self, limit: int = 10) -> pd.DataFrame:` |
| 286 | number | 1000 | `def fetch_recent_remediations(self, batch_id: Optional[str] = None, limit: int = 1000) -> pd.DataFrame:` |

#### `deterministic_engine/assessment_engine.py`: 27 hit(s), 392 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 27 | number | 100 | `completeness_score = ((total_cells - missing_cells) / total_cells * 100) if total_cells > 0 else 100` |
| 27 | percent-scale | 100 | `completeness_score = ((total_cells - missing_cells) / total_cells * 100) if total_cells > 0 else 100` |
| 40 | string-list | 5 items: regex_mismatch, invalid_date_format, value_out_of_range, invalid_numeric_value, v | `validity_issues = [v for v in violations if v.issue_type in [` |
| 48 | number | 100 | `"score": 100 - min(len(validity_issues) * 2, 100)` |
| 48 | number | 100 | `"score": 100 - min(len(validity_issues) * 2, 100)` |
| 48 | number | 2 | `"score": 100 - min(len(validity_issues) * 2, 100)` |
| 54 | string-list | 3 items: field_less_than_reference, field_greater_than_reference, month_diff_mismatch | `consistency_issues = [v for v in violations if v.issue_type in [` |
| 61 | number | 100 | `"score": 100 - min(len(consistency_issues) * 2, 100)` |
| 61 | number | 100 | `"score": 100 - min(len(consistency_issues) * 2, 100)` |
| 61 | number | 2 | `"score": 100 - min(len(consistency_issues) * 2, 100)` |
| 72 | number | 100 | `"score": 100 - min(len(uniqueness_violations) * 3, 100)` |
| 72 | number | 100 | `"score": 100 - min(len(uniqueness_violations) * 3, 100)` |
| 72 | number | 3 | `"score": 100 - min(len(uniqueness_violations) * 3, 100)` |
| 83 | number | 100 | `"score": 100 - min(len(accuracy_violations) * 2, 100)` |
| 83 | number | 100 | `"score": 100 - min(len(accuracy_violations) * 2, 100)` |
| 83 | number | 2 | `"score": 100 - min(len(accuracy_violations) * 2, 100)` |
| 129 | percent-scale | 100 | `assessment["records_with_issues"] / assessment["total_records"] * 100` |
| 136 | percent-scale | 100 | `assessment["total_records"] * 100` |
| 137 | number | 100 | `if assessment["total_records"] > 0 else 100` |
| 161 | number | 100 | `assessment["overall_dq_score"] = sum(scores) / len(scores) if scores else 100` |
| 164 | number | 10 | `assessment["top_issues"] = self._get_top_issues(violations, limit=10)` |
| 196 | number | 20 | `return dict(sorted(counter.items(), key=lambda x: -x[1])[:20])  # Top 20` |
| 198 | number | 10 | `def _get_top_issues(self, violations: List[RuleExecutionResult], limit: int = 10) -> List[Dict[str, Any]]:` |
| 259 | percent-scale | 100 | `(violations_fixed / before_violations * 100) if before_violations > 0 else 0` |
| 283 | percent-scale | 100 | `(records_improved / before_assessment["total_records"] * 100)` |
| 315 | string-list | 7 items: Total Records, Total Columns, Total Violations, Records with Issues, Records with | `"Metric": [` |
| 381 | index | 5 | `for issue in assessment.get("top_issues", [])[:5]:` |

#### `deterministic_engine/dynamic_rule_executor.py`: 2 hit(s), 597 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 55 | number | 0.2 | `temperature=self.config.get("llm", {}).get("temperature", 0.2)` |
| 228 | string-list | 8 items: %Y-%m-%d, %m/%d/%Y, %d/%m/%Y, %Y/%m/%d, %m-%d-%Y, %d-%m-%Y | `formats = [` |

#### `deterministic_engine/fix_executor.py`: 2 hit(s), 509 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 392 | number | 100 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 413 | number | 50 | `[REDACTED: line looks like it holds a credential or connection string]` |

#### `deterministic_engine/kpi_executor.py`: 4 hit(s), 334 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 53 | percent-scale | 100.0 | `return (pass_count / total_records) * 100.0` |
| 67 | number | 100.0 | `return 100.0 - self.compute_pass_rate(` |
| 196 | number | 100.0 | `return 100.0` |
| 206 | string-list | 6 items: accuracy, completeness, consistency, timeliness, uniqueness, relevance | `dimensions = ["accuracy", "completeness", "consistency", "timeliness", "uniqueness", "relevance"]` |

#### `deterministic_engine/rule_executor.py`: 5 hit(s), 423 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 90 | number | 10 | `"affected_values": violations[column].tolist()[:10]  # Sample` |
| 128 | number | 10 | `"affected_values": violations[column].tolist()[:10]` |
| 188 | number | 10 | `"duplicate_values": dup_values.tolist()[:10]` |
| 263 | number | 10 | `"affected_values": violations[column].tolist()[:10]` |
| 291 | number | 10 | `"affected_values": violations[column].tolist()[:10]` |

#### `fastapi_server.py`: 15 hit(s), 159 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 50 | number | 20 | `preview_limit: Optional[int] = Field(20, description="Max number of preview rows in response")` |
| 53 | number | 20 | `def _load_preview(df, limit: int = 20) -> List[Dict[str, object]]:` |
| 66 | number | 400 | `raise HTTPException(status_code=400, detail="data_file must be an existing file inside the project folder")` |
| 67 | string-list | 3 items: .csv, .xlsx, .xls | `if path.suffix.lower() not in (".csv", ".xlsx", ".xls"):` |
| 68 | number | 400 | `raise HTTPException(status_code=400, detail="data_file must be a .csv, .xlsx or .xls file")` |
| 78 | number | 100 | `async def get_data_preview(data_file: str, limit: int = 100):` |
| 82 | number | 20 | `return {"rows": len(df), "columns": list(df.columns), "preview": _load_preview(df, min(limit, 20))}` |
| 85 | number | 500 | `raise HTTPException(status_code=500, detail=str(exc))` |
| 109 | number | 500 | `raise HTTPException(status_code=500, detail=str(exc))` |
| 127 | number | 20 | `"preview": _load_preview(cleaned_df, request.preview_limit or 20),` |
| 132 | number | 500 | `raise HTTPException(status_code=500, detail=str(exc))` |
| 139 | number | 404 | `raise HTTPException(status_code=404, detail="No cleaned output file found")` |
| 147 | number | 404 | `raise HTTPException(status_code=404, detail="No assessment report found")` |
| 153 | number | 500 | `raise HTTPException(status_code=500, detail=str(exc))` |
| 158 | number | 8000 | `uvicorn.run("fastapi_server:app", host="127.0.0.1", port=8000, reload=True)` |

#### `hitl_dashboard/dashboard.py`: 6 hit(s), 677 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 227 | number | 50 | `sample_size = min(50, len(df))` |
| 413 | numeric-dict | 5 items: approve, reject, correct, override, escalate | `rule_stats[rule_id] = {` |
| 432 | number | 0.3 | `if perf["rejection_rate"] > 0.3  # > 30% rejection` |
| 437 | number | 0.2 | `if perf["escalation_rate"] > 0.2  # > 20% escalation` |
| 541 | number | 3 | `"suggested_action": "review_all" if len(review.violations) > 3 else "quick_review"` |
| 642 | number | 2 | `json.dump(review.to_dict(), f, indent=2)` |

#### `hitl_dashboard/server.py`: 23 hit(s), 495 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 44 | number | 2 | `json.dump(kpis, f, indent=2)` |
| 57 | number | 404 | `return jsonify({'error': 'rules file not found'}), 404` |
| 71 | number | 100 | `df = read_sample_policy_data(limit=100)` |
| 76 | number | 404 | `return jsonify({'error': 'no data file found'}), 404` |
| 87 | number | 404 | `return jsonify({'error': 'input data not found'}), 404` |
| 101 | number | 400 | `return jsonify({'error': f'failed to parse rules: {e}'}), 400` |
| 113 | number | 500 | `return jsonify({'error': str(e)}), 500` |
| 121 | format/loop | 10 | `preview = cleaned.head(10).to_dict(orient='records')` |
| 141 | number | 404 | `return jsonify({'error': 'output not found'}), 404` |
| 153 | number | 404 | `return jsonify({'error': 'rules file not found'}), 404` |
| 161 | index | 5 | `sample = interpreted[:5]` |
| 169 | number | 500 | `return jsonify({'error': str(e)}), 500` |
| 194 | number | 400 | `return jsonify({'error': 'invalid payload'}), 400` |
| 197 | number | 500 | `return jsonify({'error': str(e)}), 500` |
| 218 | number | 404 | `return jsonify({'error': 'not found'}), 404` |
| 225 | number | 400 | `return jsonify({'error': 'no payload'}), 400` |
| 229 | number | 404 | `return jsonify({'error': 'input data not found'}), 404` |
| 237 | number | 400 | `return jsonify({'error': 'column not found'}), 400` |
| 243 | number | 400 | `return jsonify({'error': 'column not found'}), 400` |
| 246 | number | 400 | `return jsonify({'error': 'unknown action'}), 400` |
| 251 | format/loop | 20 | `return jsonify({'preview_rows': df.head(20).to_dict(orient='records')})` |
| 267 | number | 500 | `return jsonify({'ok': False, 'error': str(e)}), 500` |
| 494 | number | 5000 | `app.run(host='0.0.0.0', port=5000, debug=False)` |

#### `hybrid_runtime.py`: 4 hit(s), 232 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 54 | string-list | 4 items: sample_data, dq_rules, cleansing_rules, kpis | `required_inputs = ["sample_data", "dq_rules", "cleansing_rules", "kpis"]` |
| 60 | number | 0.05 | `self.thresholds["remediation_trigger_pct"] = 0.05` |
| 143 | number | 2 | `json.dump(data, f, indent=2)` |
| 183 | number | 2 | `json_str = json.dumps(data, indent=2)` |

#### `llm/llm_client.py` (in EDAIP): 9 hit(s), 163 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 27 | number | 30 | `self.timeout = config.get("timeout", 30)` |
| 28 | number | 3 | `self.fast_timeout = config.get("fast_timeout", 3)  # Quick timeout for simple rules` |
| 33 | number | 0.1 | `self.temperature = config.get("temperature", 0.1)` |
| 49 | number | 5 | `response = requests.get(f"{self.base_url}/api/tags", timeout=5)` |
| 50 | number | 200 | `return response.status_code == 200` |
| 64 | string-list | 21 items: if , conditional, based on, depends on, calculate, aggregate | `complex_keywords = [` |
| 149 | number | 429 | `if response.status_code == 429 and attempt < self.max_attempts:` |
| 150 | number | 2 | `wait = float(response.headers.get("retry-after", 2 * attempt))` |
| 152 | number | 20 | `time.sleep(min(wait, 20))` |

#### `logging_config.py`: 4 hit(s), 73 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 52 | number | 1024 | `maxBytes=10 * 1024 * 1024,  # 10 MB` |
| 52 | number | 10 | `maxBytes=10 * 1024 * 1024,  # 10 MB` |
| 52 | number | 1024 | `maxBytes=10 * 1024 * 1024,  # 10 MB` |
| 53 | number | 5 | `backupCount=5` |

#### `rules_engine/default_cleaning.py` (in EDAIP): 21 hit(s), 510 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 14 | string-list | 16 items: , na, n/a, n.a., nan, null | `[REDACTED: line looks like it holds a credential or connection string]` |
| 18 | string-list | 5 items: yes, y, true, t, 1 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 19 | string-list | 5 items: no, n, false, f, 0 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 20 | string-list | 8 items: yes, y, true, t, no, n | `[REDACTED: line looks like it holds a credential or connection string]` |
| 30 | number | 0.8 | `DETECT_THRESHOLD = 0.8   # share of non-null values that must match for a column to be detected as a type` |
| 31 | number | 0.8 | `NUMERIC_THRESHOLD = 0.8` |
| 42 | number | 1000 | `def _sample_values(series, n=1000):` |
| 109 | number | 7 | `return bool(PHONE_CHARS_RE.match(v)) and 7 <= len(digits) <= 15` |
| 109 | number | 15 | `return bool(PHONE_CHARS_RE.match(v)) and 7 <= len(digits) <= 15` |
| 120 | number | 0.3 | `return _share(values, _phone_like) >= DETECT_THRESHOLD and formatted >= 0.3` |
| 130 | number | 12 | `if any(p > 12 for p in first_parts):` |
| 132 | number | 2 | `second_parts = [int(m.group(2)) for v in values if (m := re.match(r'^(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}', v))]` |
| 133 | number | 12 | `if any(p > 12 for p in second_parts):` |
| 148 | number | 0.5 | `if _share(values, lambda v: parse_number(v) is not None) >= 0.5:` |
| 160 | number | 5 | `if len(values) < 5:` |
| 163 | number | 20 | `return distinct <= max(20, int(len(values) * 0.05))` |
| 163 | number | 0.05 | `return distinct <= max(20, int(len(values) * 0.05))` |
| 222 | number | 2 | `if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):` |
| 284 | number | 3 | `rest = m.group(3)` |
| 287 | number | 2 | `return m.group(1).lower() + m.group(2).lower() + rest` |
| 457 | number | 2 | `old, new = m.group(1), m.group(2)` |

#### `rules_engine/fix_actions.py`: 2 hit(s), 269 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 146 | number | 10 | `if len(digit_only) >= 10:` |
| 225 | number | 99999999 | `mask = (numeric_col < 0) \| (numeric_col > 99999999)` |

#### `rules_parser.py`: 4 hit(s), 216 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 96 | string-list | 3 items: mm/dd/yyyy, yyyy-mm-dd, format | `if 'date' in column.lower() or any(x in validity_text.lower() for x in ['mm/dd/yyyy', 'yyyy-mm-dd', 'format']):` |
| 102 | string-list | 4 items: %m/%d/%Y, %d-%m-%Y, %Y-%m-%d, %m-%d-%Y | `'check_params': {'formats': ['%m/%d/%Y', '%d-%m-%Y', '%Y-%m-%d', '%m-%d-%Y']},` |
| 154 | string-list | 3 items: <, >, = | `if 'range' in accuracy_text.lower() or any(x in accuracy_text for x in ['<', '>', '=']):` |
| 211 | format/loop | 10 | `print(rules_df.head(10))` |

#### `scripts/benchmark_learning.py`: 7 hit(s), 185 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 58 | number | 1000 | `comparison_mapping_count = min(mapping_count, 1_000)` |
| 59 | number | 1000 | `comparison_row_count = min(row_count, 1_000)` |
| 90 | number | 3600 | `mapping_count * human_review_seconds_per_mapping / 3600` |
| 120 | number | 100000 | `parser.add_argument("--mappings", type=int, default=100_000)` |
| 121 | number | 100000 | `parser.add_argument("--rows", type=int, default=100_000)` |
| 125 | number | 30.0 | `default=30.0,` |
| 128 | number | 3 | `parser.add_argument("--iterations", type=int, default=3)` |

#### `scripts/fetch_neon.py`: 3 hit(s), 89 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 29 | number | 2 | `print(json.dumps(result, indent=2))` |
| 82 | number | 2 | `json.dump(result, f, indent=2, default=str)` |
| 84 | number | 2 | `print(json.dumps(result, indent=2, default=str))` |

#### `scripts/load_neon_tables.py`: 1 hit(s), 141 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 84 | number | 1000 | `execute_values(cur, insert_sql.as_string(conn), rows, template=None, page_size=1000)` |

#### `semantic_engine/interpreter.py`: 5 hit(s), 174 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 41 | number | 30 | `timeout=30` |
| 53 | number | 5 | `response = requests.get(f"{self.base_url}/api/tags", timeout=5)` |
| 54 | number | 200 | `return response.status_code == 200` |
| 119 | number | 100 | `logger.info(f"Interpreting rule: {rule_text[:100]}...")` |
| 122 | dict-of-lists | 2 items: rule_id, dimension, description, checks, fixes | `return {` |

#### `semantic_engine/rule_graph.py`: 1 hit(s), 270 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 234 | number | 2 | `json.dump(self.to_dict(), f, indent=2)` |

#### `tests/test_cli.py`: 5 hit(s), 63 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 19 | number | 2 | `"rows": [1, 2, 3]` |
| 19 | number | 3 | `"rows": [1, 2, 3]` |
| 21 | number | 3 | `assert get_failed_count(violation) == 3` |
| 28 | number | 5 | `"failed_count": 5` |
| 30 | number | 5 | `assert get_failed_count(violation) == 5` |

#### `tests/test_config_validator.py`: 5 hit(s), 120 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 23 | number | 0.05 | `"remediation_trigger_pct": 0.05` |
| 49 | number | 0.05 | `"thresholds": {"remediation_trigger_pct": 0.05},` |
| 66 | number | 1.5 | `"remediation_trigger_pct": 1.5  # Invalid: > 1` |
| 84 | number | 0.05 | `"remediation_trigger_pct": 0.05` |
| 106 | number | 0.05 | `"remediation_trigger_pct": 0.05` |

#### `tests/test_learning_store.py`: 12 hit(s), 132 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 16 | numeric-dict | 2 items: record_id, column, original_value, suggested_value, rule_id, confidence | `item = hitl.prepare_review_batch([{` |
| 17 | number | 7 | `"record_id": 7,` |
| 22 | number | 0.6 | `"confidence": 0.6,` |
| 47 | numeric-dict | 2 items: record_id, column, original_value, suggested_value, rule_id, confidence | `issue = {` |
| 48 | number | 12 | `"record_id": 12,` |
| 53 | number | 0.6 | `"confidence": 0.6,` |
| 57 | string-list | 3 items: y, , confirmed | `with patch("builtins.input", side_effect=["y", "", "confirmed"]):` |
| 86 | string-list | 5 items: approved, final, other, Unknown, Unknown | `assert result["status"].tolist() == [` |
| 93 | number | 3 | `assert store.correction_count == 3` |
| 107 | number | 100000 | `mapping_count = 100_000` |
| 127 | number | 50000 | `assert result["data"]["value"].iloc[[0, 50_000, -1]].tolist() == [` |
| 127 | string-list | 3 items: new-0, new-50000, new-99999 | `assert result["data"]["value"].iloc[[0, 50_000, -1]].tolist() == [` |

### A. IMAP-clean


#### `.streamlit/config.toml`: 1 hit(s), 5 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 3 | config-number | ['8502'] | `port = 8502` |

#### `benchmarks/benchmark_features.py`: 1 hit(s), 105 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 62 | number | 3 | `parser.add_argument("--iterations", type=int, default=3)` |

#### `benchmarks/benchmark_outputs.py`: 16 hit(s), 165 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 39 | number | 5 | `top_k: int = 5,` |
| 60 | numeric-dict | 3 items: source_system, source_table, source_column, target_system, target_table, target_c | `{` |
| 67 | number | 0.8 | `"ml_score": 0.8,` |
| 68 | number | 0.8 | `"fuzzy_score": 0.8,` |
| 69 | number | 0.8 | `"combined_score": 0.8,` |
| 77 | numeric-dict | 16 items: source_table, source_column, target_table, target_column, fuzzy_name, name_exact | `{` |
| 82 | number | 0.8 | `"fuzzy_name": 0.8,` |
| 93 | number | 0.8 | `"semantic_score": 0.8,` |
| 95 | number | 0.8 | `"ml_score": 0.8,` |
| 96 | number | 0.8 | `"fuzzy_score": 0.8,` |
| 97 | number | 0.8 | `"combined_score": 0.8,` |
| 110 | number | 10 | `parser.add_argument("--iterations", type=int, default=10)` |
| 111 | number | 5 | `parser.add_argument("--top-k", type=int, default=5)` |
| 154 | number | 1000 | `median_ms = statistics.median(timings) * 1000` |
| 155 | number | 1000 | `range_ms = (min(timings) * 1000, max(timings) * 1000)` |
| 155 | number | 1000 | `range_ms = (min(timings) * 1000, max(timings) * 1000)` |

#### `check_neon_connection.py`: 2 hit(s), 59 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 9 | string-list | 5 items: DB_HOST, DB_NAME, DB_USER, [REDACTED: line looks like it holds a cr, DB_PORT | `required_vars = [` |
| 29 | number | 5432 | `port=int(os.getenv("DB_PORT", 5432)),` |

#### `config.py`: 7 hit(s), 172 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 40 | string-list | 4 items: client_source_connection, source_connection_id, connection_id, connection_name | `preferred = [` |
| 102 | index | 8 | `run_id = f"run_{uuid.uuid4().hex[:8]}"` |
| 138 | numeric-dict | 3 items: negative_ratio, test_size, random_state | `"train": {` |
| 139 | number | 3 | `"negative_ratio": 3,` |
| 140 | number | 0.2 | `"test_size": 0.2,` |
| 141 | number | 42 | `"random_state": 42` |
| 145 | number | 5 | `"top_k": 5,` |

#### `configs/config.yaml`: 11 hit(s), 257 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 222 | config-number | ['3'] | `negative_ratio: 3` |
| 223 | config-number | ['0.2'] | `test_size: 0.2` |
| 224 | config-number | ['42'] | `random_state: 42` |
| 227 | config-number | ['5'] | `top_k: 5` |
| 228 | config-number | ['0.7'] | `threshold: 0.7` |
| 237 | config-number | ['0.70'] | `combined_min: 0.70` |
| 240 | config-number | ['0.40'] | `ml_min: 0.40` |
| 241 | config-number | ['0.20'] | `fuzzy_min: 0.20` |
| 244 | config-number | ['0.45'] | `tfidf_sim_threshold: 0.45` |
| 247 | config-number | ['0.08'] | `best_vs_second_margin: 0.08` |
| 250 | config-number | ['0.25'] | `[REDACTED: line looks like it holds a credential or connection string]` |

#### `configs/neon_training.yaml` (in EDAIP): 14 hit(s), 47 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 24 | config-number | ['0.7'] | `label_similarity_threshold: 0.7` |
| 25 | config-number | ['0.5'] | `min_table_similarity: 0.5      # table names (prefix like LEG_/LP_ ignored) must be this similar to pair` |
| 28 | config-number | ['1000'] | `sample_rows: 1000              # rows read per table` |
| 29 | config-number | ['3'] | `negative_ratio: 3` |
| 30 | config-number | ['0.2'] | `test_size: 0.2` |
| 31 | config-number | ['42'] | `random_state: 42` |
| 34 | config-number | ['0.7'] | `promote_min_auc: 0.7` |
| 39 | config-number | ['10'] | `top_k: 10                      # target candidates scored per source column` |
| 41 | config-number | ['0.6'] | `ml: 0.6                      #   model: does the data agree` |
| 42 | config-number | ['0.25'] | `name: 0.25                   #   column-name similarity` |
| 43 | config-number | ['0.15'] | `table: 0.15                  #   table-name similarity (prefixes like LEG_/LP_ ignored)` |
| 44 | config-number | ['0.6'] | `name_only_cap: 0.6             # columns without data: match score = name similarity * this` |
| 45 | config-number | ['0.7'] | `match_threshold: 0.7           # default slider value` |
| 46 | config-number | ['1000'] | `max_upload_rows: 1000          # rows per uploaded table used for scoring` |

#### `dashboard.py`: 29 hit(s), 492 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 32 | number | 1000 | `SAMPLE_ROWS = int(tr_cfg.get("sample_rows", 1000))` |
| 34 | number | 10 | `TOP_K = int(dash_cfg.get("top_k", 10))` |
| 36 | number | 0.6 | `NAME_ONLY_CAP = float(dash_cfg.get("name_only_cap", 0.6))` |
| 37 | number | 0.7 | `DEFAULT_THRESHOLD = float(dash_cfg.get("match_threshold", 0.7))` |
| 46 | number | 3600 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 52 | index | 5 | `raise ValueError(f"Source and target share table names: {sorted(overlap)[:5]}")` |
| 169 | percent-scale | 100 | `return "—" if pd.isna(x) else f"{x * 100:.1f}%"` |
| 204 | number | 0.01 | `thresh = st.sidebar.slider("Match score threshold", 0.0, 1.0, DEFAULT_THRESHOLD, 0.01,` |
| 268 | number | 10 | `sample_vals = tbl_df[col_name].dropna().unique()[:10]` |
| 285 | percent-scale | 100.0 | `match_pct = (matched / total_src_cols * 100.0) if total_src_cols else 0.0` |
| 289 | number | 6 | `c1, c2, c3, c4, c5, c6 = st.columns(6)` |
| 300 | percent-scale | 100 | `f"can be compared. Their match score is capped at {NAME_ONLY_CAP * 100:.0f}% and they need review."` |
| 304 | number | 0.1 | `col1, spacer1, col2 = st.columns([1, 0.1, 1])` |
| 308 | number | 5 | `fig, ax = plt.subplots(figsize=(5,5), facecolor="none")` |
| 308 | number | 5 | `fig, ax = plt.subplots(figsize=(5,5), facecolor="none")` |
| 315 | number | 90 | `startangle=90,` |
| 316 | number | 14 | `textprops={'fontsize': 14}` |
| 320 | number | 14 | `autotext.set_fontsize(14)` |
| 326 | number | 14 | `text.set_fontsize(14)` |
| 332 | number | 200 | `fig.savefig(buf, format="png", transparent=True, dpi=200, bbox_inches="tight")` |
| 346 | percent-scale | 100 | `by_src["match_rate"] = np.where(by_src["total"] > 0, by_src["matched"] / by_src["total"] * 100, 0)` |
| 353 | format/loop | 5 | `sample_vals = df_src.head(5).to_dict()` |
| 371 | number | 500 | `height=500` |
| 377 | number | 1.5 | `marker_line_width=1.5,` |
| 383 | number | 110 | `yaxis=dict(range=[0, 110]),` |
| 384 | number | 45 | `xaxis_tickangle=-45` |
| 455 | string-list | 3 items: source_table, source_column, rank | `all_rows = all_rows.sort_values(["source_table", "source_column", "rank"])` |
| 456 | percent-scale | 100 | `st.caption(f"{len(all_rows)} rows · threshold {thresh * 100:.0f}%")` |
| 470 | number | 500 | `st.dataframe(styled_full, width="stretch", height=500, hide_index=True)` |

#### `docker-compose.yml`: 1 hit(s), 20 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 1 | config-number | ['3.9'] | `version: "3.9"` |

#### `generate_mappings.py`: 1 hit(s), 82 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 78 | format/loop | 10 | `print(output_df.head(10))` |

#### `generate_tables.py`: 1 hit(s), 88 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 56 | number | 2 | `if len(headers) < 2:` |

#### `governance/confidence_scorer.py`: 6 hit(s), 16 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 4 | numeric-dict | 4 items: name_similarity, data_similarity, context_match, type_compatibility | `weights = {` |
| 5 | number | 0.4 | `"name_similarity": 0.4,` |
| 6 | number | 0.3 | `"data_similarity": 0.3,` |
| 7 | number | 0.2 | `"context_match": 0.2,` |
| 8 | number | 0.1 | `"type_compatibility": 0.1` |
| 15 | format/loop | 4 | `return round(score, 4)` |

#### `governance/explanation_builder.py`: 2 hit(s), 16 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 6 | number | 0.8 | `if row["name_similarity"] > 0.8:` |
| 12 | number | 0.7 | `if row["context_match"] > 0.7:` |

#### `governance/review_policy.py`: 2 hit(s), 4 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 2 | number | 0.85 | `AUTO_APPROVE = 0.85` |
| 3 | number | 0.6 | `HUMAN_REVIEW = 0.60` |

#### `ingestion/config_builder.py`: 1 hit(s), 18 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 12 | number | 0.6 | `"threshold": 0.6` |

#### `ingestion/context/table_context.py`: 3 hit(s), 19 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 8 | dict-of-lists | 4 items: policy, claim, customer, billing | `domains = {` |
| 11 | string-list | 3 items: customer, party, insured | `"customer": ["customer", "party", "insured"],` |
| 12 | string-list | 3 items: bill, payment, invoice | `"billing": ["bill", "payment", "invoice"]` |

#### `ingestion/db_client.py`: 1 hit(s), 55 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 22 | number | 5432 | `port=int(os.getenv("DB_PORT", 5432)),` |

#### `ingestion/neon_dataset.py`: 8 hit(s), 436 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 47 | number | 2 | `PG_INT_MAX = 2**63 - 1` |
| 47 | number | 63 | `PG_INT_MAX = 2**63 - 1` |
| 98 | number | 60 | `base = base[:60]` |
| 99 | number | 2 | `ident, i = base, 2` |
| 101 | number | 56 | `ident = f"{base[:56]}_{i}"` |
| 298 | string-list | 3 items: BIGINT, NUMERIC, DOUBLE PRECISION | `if t in ("BIGINT", "NUMERIC", "DOUBLE PRECISION"):` |
| 310 | number | 1000 | `sample_rows: Optional[int] = 1000,` |
| 382 | string-list | 5 items: role, table_name, row_count, column_count, loaded_at | `return pd.DataFrame(rows, columns=["role", "table_name", "row_count", "column_count", "loaded_at"])` |

#### `ingestion/synonyms_builder.py`: 1 hit(s), 14 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 13 | number | 2 | `json.dump(synonyms, f, indent=2)` |

#### `merge.py`: 1 hit(s), 71 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 13 | string-list | 4 items: source_table, source_column, target_table, target_column | `key_cols = ["source_table", "source_column", "target_table", "target_column"]` |

#### `src/agent.py`: 30 hit(s), 540 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 17 | number | 0.5 | `combined_threshold: float = 0.50,` |
| 18 | number | 0.4 | `ml_threshold: float = 0.40,` |
| 19 | number | 0.2 | `fuzzy_threshold: float = 0.20,` |
| 20 | number | 0.45 | `tfidf_sim_threshold: float = 0.45,` |
| 21 | number | 0.08 | `best_vs_second_margin: float = 0.08,` |
| 22 | number | 0.25 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 24 | number | 3 | `top_k: int = 3,` |
| 25 | number | 200 | `sample_values_n: int = 200,` |
| 87 | number | 2 | `def __init__(self, ngram_range=(1,2), min_df=1):` |
| 114 | number | 200 | `def infer_value_type_from_series(series: pd.Series, sample_n: int = 200) -> Tuple[str, Dict[str,int]]:` |
| 120 | numeric-dict | 6 items: email, phone, date, numeric, code_like, text | `counts = {"email":0, "phone":0, "date":0, "numeric":0, "code_like":0, "text":0}` |
| 141 | number | 20 | `if len(v) <= 20 and re.match(r"^[A-Za-z0-9\-\_\/]+$", v):` |
| 156 | number | 200 | `def load_table_column_samples(cfg_raw: Dict[str, Any], table_name: str, column_name: str, n: int = 200) -> List[str]:` |
| 201 | number | 200 | `def sample_column_series(cfg_raw: Dict[str, Any], table: str, column: str, n: int = 200) -> pd.Series:` |
| 229 | string-list | 4 items: combined_score, ml_score, score, best_score | `for c in ("combined_score", "ml_score", "score", "best_score"):` |
| 238 | number | 0.4 | `return float(0.4 * float(ml) + 0.2 * float(fuzzy))` |
| 238 | number | 0.2 | `return float(0.4 * float(ml) + 0.2 * float(fuzzy))` |
| 297 | number | 10 | `tfidf_sim = self.semantic.pairwise_max_similarity(left_texts[:10], right_texts[:10])` |
| 297 | number | 10 | `tfidf_sim = self.semantic.pairwise_max_similarity(left_texts[:10], right_texts[:10])` |
| 306 | number | 0.05 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 348 | number | 0.6 | `type_score = 1.0 if (s_type == t_type and s_type != "text") else 0.6 if s_type == t_type else 0.0` |
| 353 | number | 10 | `right_texts = [normalize_text(col)] + t_sample[:10]` |
| 355 | number | 10 | `tfidf_sim = self.semantic.pairwise_max_similarity(left_texts[:10], right_texts[:10])` |
| 355 | number | 10 | `tfidf_sim = self.semantic.pairwise_max_similarity(left_texts[:10], right_texts[:10])` |
| 359 | number | 0.2 | `score = 0.5 * type_score + 0.3 * overlap + 0.2 * tfidf_sim` |
| 359 | number | 0.5 | `score = 0.5 * type_score + 0.3 * overlap + 0.2 * tfidf_sim` |
| 359 | number | 0.3 | `score = 0.5 * type_score + 0.3 * overlap + 0.2 * tfidf_sim` |
| 362 | number | 0.3 | `score += 0.3` |
| 367 | number | 0.5 | `if best_candidate and best_candidate["score"] >= 0.5:` |
| 512 | string-list | 3 items: keep_agent, reasons_agent, diag | `kept_df = pd.DataFrame(kept) if kept else pd.DataFrame(columns=df.columns.tolist() + ["keep_agent","reasons_agent","diag` |

#### `src/features.py` (in EDAIP): 15 hit(s), 507 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 23 | string-list | 5 items: int, decimal, numeric, float, double | `if any(k in d for k in ["int", "decimal", "numeric", "float", "double"]):` |
| 25 | string-list | 4 items: char, varchar, text, string | `if any(k in d for k in ["char", "varchar", "text", "string"]):` |
| 67 | numeric-dict | 4 items: value_overlap, mean_diff, std_diff, avg_strlen_diff | `feats = {` |
| 81 | number | 200 | `s_sample = s_vals.sample(min(200, len(s_vals)), random_state=42)` |
| 81 | number | 42 | `s_sample = s_vals.sample(min(200, len(s_vals)), random_state=42)` |
| 82 | number | 200 | `t_sample = t_vals.sample(min(200, len(t_vals)), random_state=42)` |
| 82 | number | 42 | `t_sample = t_vals.sample(min(200, len(t_vals)), random_state=42)` |
| 125 | number | 1e-05 | `denom = max(s_vals.max(), t_vals.max(), 1) + 1e-5` |
| 251 | number | 1000 | `sample_rows: int = 1000,` |
| 326 | number | 3 | `negative_ratio: float = 3,` |
| 327 | number | 42 | `random_state: int = 42,` |
| 431 | number | 100 | `else max(100, (len(src_cols) * len(tgt_cols)) // 50)` |
| 431 | number | 50 | `else max(100, (len(src_cols) * len(tgt_cols)) // 50)` |
| 480 | string-list | 13 items: fuzzy_name, name_exact_norm, dtype_compat, len_diff, null_gap, uniq_gap | `feature_cols = [` |
| 502 | number | 1000 | `def build_features(cfg, synonyms, sample_rows: int = 1000):` |

#### `src/mapping_service.py` (in EDAIP): 11 hit(s), 184 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 65 | number | 2 | `if len(names) < 2:` |
| 68 | number | 0.6 | `[REDACTED: line looks like it holds a credential or connection string]` |
| 119 | number | 10 | `top_k: int = 10,` |
| 121 | number | 0.6 | `name_only_cap: float = 0.6,` |
| 127 | string-list | 10 items: source_table, source_column, target_table, predicted_target_column, match_score, | `out_cols = ["source_table", "source_column", "target_table", "predicted_target_column",` |
| 164 | number | 0.6 | `w = {"ml": 0.6, "name": 0.25, "table": 0.15, **(weights or {})}` |
| 164 | number | 0.25 | `w = {"ml": 0.6, "name": 0.25, "table": 0.15, **(weights or {})}` |
| 164 | number | 0.15 | `w = {"ml": 0.6, "name": 0.25, "table": 0.15, **(weights or {})}` |
| 164 | numeric-dict | 3 items: ml, name, table | `w = {"ml": 0.6, "name": 0.25, "table": 0.15, **(weights or {})}` |
| 168 | number | 1e-09 | `name_only = (w["name"] * cand["name_score"] + w["table"] * cand["table_name_score"])         / max(w["name"] + w["table"` |
| 173 | string-list | 4 items: source_table, source_column, match_score, table_name_score | `["source_table", "source_column", "match_score", "table_name_score"],` |

#### `src/models.py`: 3 hit(s), 19 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 12 | number | 42 | `def make_model_bundle(feature_columns: list, random_state: int = 42) -> ModelBundle:` |
| 14 | number | 300 | `clf = HistGradientBoostingClassifier(random_state=random_state, max_iter=300)` |
| 15 | number | 300 | `reg = HistGradientBoostingRegressor(random_state=random_state, max_iter=300)` |

#### `src/pre_features.py`: 19 hit(s), 229 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 26 | number | 2 | `vect = TfidfVectorizer(analyzer='char', ngram_range=(2,3))` |
| 26 | number | 3 | `vect = TfidfVectorizer(analyzer='char', ngram_range=(2,3))` |
| 28 | index | 2 | `return float(cosine_similarity(tfidf[0:1], tfidf[1:2])[0,0])` |
| 49 | string-list | 5 items: int, decimal, numeric, float, double | `if any(k in d for k in ["int", "decimal", "numeric", "float", "double"]):` |
| 51 | string-list | 4 items: char, varchar, text, string | `if any(k in d for k in ["char", "varchar", "text", "string"]):` |
| 67 | numeric-dict | 4 items: value_overlap, mean_diff, std_diff, avg_strlen_diff | `feats = {` |
| 78 | number | 200 | `s_sample = s_vals.sample(min(200, len(s_vals)), random_state=42)` |
| 78 | number | 42 | `s_sample = s_vals.sample(min(200, len(s_vals)), random_state=42)` |
| 79 | number | 200 | `t_sample = t_vals.sample(min(200, len(t_vals)), random_state=42)` |
| 79 | number | 42 | `t_sample = t_vals.sample(min(200, len(t_vals)), random_state=42)` |
| 99 | number | 3 | `def cosine_ngrams(s1: str, s2: str, n: int = 3) -> float:` |
| 117 | number | 3 | `cosine = cosine_ngrams(s_col, t_col, n=3)` |
| 133 | numeric-dict | 4 items: value_overlap, mean_diff, std_diff, avg_strlen_diff | `extra_feats = _extra_data_features(s_df[s_col], t_df[t_col]) if s_df is not None and t_df is not None and s_col in s_df.` |
| 154 | number | 1000 | `def build_feature_matrix(cfg, synonyms: Dict[str, list], sample_rows: int = 1000,` |
| 186 | number | 42 | `rng = random.Random(getattr(cfg.train, "random_state", 42))` |
| 187 | number | 100 | `neg_needed = int(len(labels) * negative_ratio) if labels else max(100, len(src_cols) * len(tgt_cols)//50)` |
| 187 | number | 50 | `neg_needed = int(len(labels) * negative_ratio) if labels else max(100, len(src_cols) * len(tgt_cols)//50)` |
| 208 | string-list | 14 items: fuzzy_name, name_exact_norm, levenshtein, jaccard, cosine, dtype_compat | `feature_cols = [` |
| 227 | number | 1000 | `def build_features(cfg, synonyms, sample_rows: int = 1000):` |

#### `src/predict.py`: 4 hit(s), 280 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 217 | number | 0.4 | `0.4 * candidates["ml_score"]` |
| 218 | number | 0.2 | `+ 0.2 * candidates["fuzzy_score"]` |
| 219 | number | 0.2 | `+ 0.2 * candidates.get("semantic_score", 0.0)` |
| 220 | number | 0.2 | `+ 0.2 * candidates.get("pattern_score", 0.0)` |

#### `src/pretrain.py`: 6 hit(s), 106 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 23 | number | 50000 | `raw_data = f.read(50000)  # read first 50KB` |
| 30 | number | 4 | `if len(df.columns) < 4:` |
| 36 | index | 2 | `df.columns[2]: "target_table",` |
| 37 | index | 3 | `df.columns[3]: "target_column",` |
| 42 | string-list | 4 items: source_table, source_column, target_table, target_column | `expected = ["source_table", "source_column", "target_table", "target_column"]` |
| 81 | index | 5 | `df = df.iloc[:, :5]` |

#### `src/profiler.py` (in EDAIP): 2 hit(s), 61 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 25 | format/loop | 20 | `top_values = s2.value_counts().head(20).index.tolist()` |
| 28 | number | 1000 | `def profile_all(root: str, files_map: Dict[str,str], sample_rows: int = 1000) -> Dict[str, Dict[str, Dict]]:` |

#### `src/train.py`: 5 hit(s), 77 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 33 | number | 42 | `def make_model(random_state=42):` |
| 34 | number | 300 | `rf = RandomForestClassifier(n_estimators=300, max_depth=None, random_state=random_state)` |
| 35 | number | 200 | `hgb = HistGradientBoostingClassifier(max_iter=200, random_state=random_state)` |
| 51 | number | 1000 | `X, y, full = build_features(cfg, synonyms, sample_rows=1000)` |
| 66 | number | 0.5 | `f1 = f1_score(y_test, (prob >= 0.5).astype(int)) if len(set(y_test)) > 1 else float("nan")` |

#### `src/utils/io_utils.py` (in EDAIP): 4 hit(s), 84 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 17 | number | 2 | `def write_json(obj: Any, path: str \| Path, indent: int = 2) -> None:` |
| 34 | number | 500 | `def load_csvs(root: str \| Path, files_map: Dict[str, str], nrows: int \| None = 500) -> Dict[str, pd.DataFrame]:` |
| 73 | string-list | 4 items: PRIMARY KEY, FOREIGN KEY, CONSTRAINT, UNIQUE | `if line.upper().startswith(("PRIMARY KEY","FOREIGN KEY","CONSTRAINT","UNIQUE")):` |
| 78 | number | 2 | `dtype = cm.group(2)` |

#### `src/utils/text_sim.py` (in EDAIP): 6 hit(s), 59 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 36 | number | 3 | `def char_ngrams(s: str, n: int = 3) -> List[str]:` |
| 40 | number | 3 | `def cosine_ngrams(a: str, b: str, n: int = 3) -> float:` |
| 54 | number | 0.3 | `return 0.4 * levenshtein_ratio(a,b) + 0.3 * jaccard(a,b) + 0.3 * cosine_ngrams(a,b,3)` |
| 54 | number | 0.4 | `return 0.4 * levenshtein_ratio(a,b) + 0.3 * jaccard(a,b) + 0.3 * cosine_ngrams(a,b,3)` |
| 54 | number | 0.3 | `return 0.4 * levenshtein_ratio(a,b) + 0.3 * jaccard(a,b) + 0.3 * cosine_ngrams(a,b,3)` |
| 54 | number | 3 | `return 0.4 * levenshtein_ratio(a,b) + 0.3 * jaccard(a,b) + 0.3 * cosine_ngrams(a,b,3)` |

#### `synonyms.py`: 5 hit(s), 72 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 35 | number | 5 | `df = pd.read_csv(tgt_path, nrows=5)  # small sample for speed` |
| 46 | number | 5 | `src_df = pd.read_csv(src_path, nrows=5)` |
| 56 | number | 0.7 | `if similar(src_col, tgt_col) > 0.7:  # threshold can be adjusted` |
| 64 | number | 2 | `json.dump(synonyms, f, indent=2)` |
| 67 | number | 2 | `print(json.dumps(synonyms, indent=2))` |

#### `training/model_evaluator.py`: 2 hit(s), 107 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 24 | number | 0.01 | `min_auc_improvement: float = 0.01,` |
| 25 | number | 0.01 | `min_ap_improvement: float = 0.01,` |

#### `training/model_registry.py`: 1 hit(s), 135 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 131 | number | 2 | `json.dump(registry, f, indent=2)` |

#### `training/retrain_pipeline.py`: 4 hit(s), 117 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 23 | number | 500 | `min_samples: int = 500,` |
| 24 | number | 0.05 | `min_positive_ratio: float = 0.05,` |
| 77 | string-list | 5 items: value_overlap, mean_diff, std_diff, avg_strlen_diff, pattern_score | `data_signal = X[[` |
| 88 | number | 0.8 | `if metadata_only_ratio > 0.8:` |

#### `training/train_from_neon.py` (in EDAIP): 14 hit(s), 294 lines

| Line | Kind | Value | Code |
|---:|---|---|---|
| 52 | string-list | 3 items: fuzzy_name, name_exact_norm, semantic_score | `NAME_FEATURES = ["fuzzy_name", "name_exact_norm", "semantic_score"]` |
| 69 | string-list | 4 items: source_table, source_column, target_table, target_column | `required = ["source_table", "source_column", "target_table", "target_column"]` |
| 75 | index | 2 | `labels.setdefault(f"{r[0]}::{r[1]}", []).append(f"{r[2]}::{r[3]}")` |
| 75 | index | 3 | `labels.setdefault(f"{r[0]}::{r[1]}", []).append(f"{r[2]}::{r[3]}")` |
| 177 | number | 1000 | `sample_rows = int(tr.get("sample_rows", 1000))` |
| 178 | number | 3 | `negative_ratio = float(tr.get("negative_ratio", 3))` |
| 179 | number | 0.2 | `test_size = float(tr.get("test_size", 0.2))` |
| 180 | number | 42 | `random_state = int(tr.get("random_state", 42))` |
| 181 | number | 0.7 | `threshold = float(tr.get("label_similarity_threshold", 0.7))` |
| 183 | number | 0.5 | `min_table_sim = float(tr.get("min_table_similarity", 0.5))` |
| 195 | index | 5 | `raise RuntimeError(f"Source and target share table names, cannot disambiguate: {sorted(overlap)[:5]}")` |
| 233 | number | 2 | `if X.empty or y.nunique() < 2:` |
| 253 | number | 0.5 | `"f1": float(f1_score(y_test, (prob >= 0.5).astype(int))),` |
| 276 | number | 2 | `labels_out.write_text(json.dumps(synonyms, indent=2), encoding="utf-8")` |
