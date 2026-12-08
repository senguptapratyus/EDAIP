# Plan: configurable, self-training DQ and mapping, with per-client storage

Status: **approved 2026-12-08.** Implementation is on branch `phase-2-dq-imap`. Companion document: [DQ_IMAP_AUDIT.md](DQ_IMAP_AUDIT.md) (every hardcoded value, with
file and line).

The base EDAIP rules still hold: AI proposes and a person or a pre-approved rule approves; one
review queue; an append-only, hash-chained audit log; Bronze, Silver and Gold layers; the LLM never
calculates numbers; the LLM is optional and everything works without it.

---

## 0. Decisions I need from you

My recommendation comes first in each case.

| # | Question | Recommendation | Why |
|---|---|---|---|
| D1 | Where does the refactoring happen? | **In EDAIP's copies** (`packages/*/vendored` plus new modules). `E:\LR 1\DQ_Validator` and `E:\LR 1\IMAP-clean` stay untouched as reference. | CLAUDE.md says never modify the originals, and DQ_Validator has a live Neon password in its `.env`. The definition of done then means "no bare literal in the DQ and mapping code EDAIP runs". Alternative: also patch the originals, which needs your explicit go-ahead to break that rule. |
| D2 | Storage backend when there is no Neon key | **Two backends behind one interface.** `neon` (one Neon project per client) is used when `tenancy.backend = neon`, and fails with a clear message if `NEON_API_KEY` is missing. `local` (one database per client on the compose Postgres, identical schema layout) is used for development and CI. | You asked for Neon. The base design says free/local first and "works without outside accounts", and CI has no Neon key. The schema-per-phase logic is identical in both; only "create a project" differs. |
| D3 | Where do the review queue and audit log live? | **In each client's project, in a 7th schema `governance`**, created at provisioning, before ingestion. The control plane keeps only routing, config, and platform-level audit (provisioning, config changes). | Review items carry affected rows and column names, which is client data. Keeping them in one shared table would mix clients' data. The append-only trigger and hash chain move with them, one chain per client. Alternative: keep them central with no row data, only pointers into the client's project. |
| D4 | Can a client's mappings be auto-approved before that client has its own trained model? | **No.** Until the client's own model has passed evaluation on at least `mapping.retrain.min_per_class` approvals and rejections, every mapping goes to a person, whatever its score. | The cold-start model learned from synthetic data, not from this client's reviewers. Its scores are not yet calibrated for this client's schemas. |
| D5 | Should DQ cleaning proposals ever be auto-approved? | **Yes, but only learned ones**: a cleaning rule auto-approves for a client only after that client's reviewers have accepted it often enough (section 3.4). Row removals, inferred rules and high-risk items never auto-approve. | Your brief asks for a per-client DQ auto-approve threshold. Cleaning rules have no model score, so the only honest confidence is the client's own acceptance record. |
| D6 | Neon region and plan | Your choice. I need the region (e.g. `aws-ap-southeast-1`) and whether the account is on the Free plan. | Free-plan limits (number of projects, storage, compute hours) cap how many clients fit. I will read the current limits from Neon's docs at implementation time and enforce them in config. |

**Things only you can provide**, needed at the step shown and not before:

- `NEON_API_KEY` (and `NEON_ORG_ID` if your account requires it) in `.env`. Needed for step 5.
- `KAGGLE_USERNAME` and `KAGGLE_KEY` in the environment (or `~/.kaggle/kaggle.json`). Needed for step 7.
  Both are **not set** today. Without them I will stop at that step and tell you; I will not
  invent replacement rows.

---

## 1. Where every number will live

### 1.1 Config registry (control plane)

Two tables in the control-plane database:

- `config_default(key, value jsonb, value_type, min, max, reason, source, version)`: platform
  defaults. `source` says where the value came from (for example
  `IMAP-clean src/mapping_service.py:164` or `new: proposed in DQ_IMAP_PLAN.md`).
- `client_config(client_id, key, value, set_by, set_at, reason)`: per-client overrides.

Rules:

- Code reads values through one function, `config.get(client_id, key)`. It returns the override
  if there is one, else the default. Bounds and types are validated on write and on read.
  **A missing key is an error, never a silent fallback**: the audit found code defaults that
  contradicted YAML (finding 6).
- Every change writes a platform audit event with old value, new value, who and why. Changes need
  the admin role and a reason.
- Defaults are seeded by an Alembic migration from `configs/defaults/*.yaml`. Each entry carries its
  `reason` and `source`. At runtime nothing reads the YAML. It is only the documented seed, so a
  fresh database and a reviewed diff show the same thing.
- `configs/thresholds.yaml` and `configs/mapping.yaml` move into the seed files and are removed.
- Values that are facts or security lists (class X in the audit) stay in code as **named constants**
  with a one-line reason (for example `MAX_MONTH = 12  # calendar fact`). They are not tuning knobs.

### 1.2 Seed values

Seed values are the audited literals, so default behaviour stays the same where it already worked.
Entries marked **new** don't exist in either tool today and are my proposals. Change them freely.

---

## 2. Mapping (IMAP): from a fixed blend to a learned, calibrated model

### 2.1 Feature extractor

Each feature is one independent signal in [0, 1] and scale-free, so a model trained on one client
transfers to another. New signals are added here as features, never as weights.

| Feature | Definition | Replaces (audit) |
|---|---|---|
| `name_levenshtein` | SequenceMatcher ratio of normalised names | part of the fixed 0.4/0.3/0.3 blend (`text_sim.py:54`) |
| `name_token_jaccard` | Jaccard of word tokens (snake_case and camelCase split) | part of the same blend |
| `name_char_ngram_cosine` | cosine of character n-grams, `n = mapping.name_ngram_n` | part of the same blend, `n=3` |
| `name_exact_norm` | 1 if names are equal after normalising | kept |
| `name_containment` | one name's tokens contained in the other's (`cust_id` ⊂ `customer_id` after expansion) | new |
| `table_name_similarity` | Levenshtein ratio of table names, shared prefix removed | the 0.15 `table` weight |
| `declared_type_match` | 1, 0.5 or 0 for same family, compatible family or incompatible, using `mapping.type_vocabulary` | `dtype_compat` all-or-nothing and the word lists at `features.py:23-27` |
| `semantic_type_match` | both columns' types as detected by EDAIP's DQ detectors (email, phone, date, numeric, category, url, text) agree | new; reuses `default_cleaning.detect_column_type` |
| `value_jaccard` | Jaccard of sampled distinct values | `value_overlap` |
| `value_containment` | share of source distinct values found in the target | new |
| `cardinality_ratio` | min(distinct) / max(distinct) | `uniq_gap` (a raw count difference) |
| `null_rate_similarity` | 1 − abs(null-rate difference) | `null_gap` |
| `numeric_distribution_similarity` | 1 − Kolmogorov-Smirnov statistic on numeric samples | `mean_diff`, `std_diff`, numeric `pattern_score` (scale-dependent, finding 7) |
| `length_similarity` | 1 − abs(mean-length difference) / max(mean length) | `avg_strlen_diff` and text `pattern_score` (skipped under pandas 3, finding 8) |
| `shape_similarity` | cosine of value-shape histograms (`Aa9` classes, e.g. `AAA-9999`) | new |
| `top_values_jaccard` | Jaccard of the top `mapping.top_values_n` values | `top_overlap` |
| `has_data` | 1 if both columns have values | today's branch between two formulas |

Optional, not in the first version: embedding similarity of names and descriptions through the
hosted API. It would follow the no-local-LLM rule and be off when no key is set.

### 2.2 Learned combiner

- **Model:** logistic regression (L2, `C = mapping.lr.C`) on the features above. The label is
  "this mapping is correct".
- **Why logistic regression first:** with a few hundred reviewer decisions it is stable, and its
  probabilities are close to calibrated. It is also fully inspectable: the coefficients are stored
  as **JSON in `mapping.model_versions`**, not as a pickle. That removes the pickle-loading risk and,
  once the old model is retired, the numpy/pandas/scikit-learn/scipy pins in `edaip-mapping`.
  A gradient-boosted model can be added later behind the same interface, once a client has enough
  labels (`mapping.model.gbt_min_labels`, **new**) and with isotonic calibration.
- **Prior model (version 0).** Trained by a script, not by hand, on the synthetic generator's
  labelled schema pairs (section 5.1). This produces positives, hard negatives (same-looking
  columns that are not matches) and ambiguous pairs, all with known answers, from fixed seeds.
  It is reproducible: same seed, same coefficients, checked by a test. It is **never trained on the
  Kaggle data**, because that data is used to test it.
- **Per-client model.** Trained on the client's feedback plus the prior's training set, with the
  prior's rows weighted `k / (k + n)`, where `n` is the client's feedback count and
  `k = mapping.retrain.prior_strength` (**new**, seed 50). The client's own decisions take over as
  they accumulate; with no feedback the model *is* the prior.
- **Calibration check, recorded with every version:** Brier score, log loss, expected calibration
  error (`mapping.calibration.bins`, **new**, seed 10), ROC AUC, and counts per class. All are
  measured on a time-ordered hold-out (the newest `mapping.retrain.holdout_share` of feedback,
  seed 0.2 from IMAP's `test_size`).

### 2.3 The ceiling: never 1.0, enforced in code

```python
# app/mapping/confidence.py
def finalise(p: float, ceiling: float) -> float:
    """Every mapping confidence passes through here, from any model or the cold-start path."""
    if not (0.0 < ceiling < 1.0):
        raise ConfigError("mapping.confidence_ceiling must be strictly between 0 and 1")
    if not math.isfinite(p):
        raise ValueError("confidence is not a finite number")
    return min(max(p, 0.0), ceiling)
```

- `mapping.confidence_ceiling` = **0.97** (**new**). The config table has a CHECK constraint
  `0 < value < 1`. A client override may only lower it.
- The function rejects a bad ceiling *before* clamping. A misconfigured or retrained model can
  therefore never produce 1.0. If the config is missing, the run fails rather than guessing.
- **Why 0.97:** two schemas written independently can always disagree in ways the data sample does
  not show (a reused column name, a unit change, a code list that changed meaning). The 0.03 left
  over is that unobservable risk. 0.97 also leaves room above the 0.90 auto-approve threshold, so
  "strong" (0.91) and "very strong" (0.96) stay distinguishable. Any value below 1 meets the rule;
  0.97 is a judgment call.
- Tests: a property test feeds `finalise` extreme probabilities (1.0, 1 − 1e-12, NaN, inf, negative)
  and checks the result is always below 1. Every test-matrix run (section 6) also asserts
  `max(confidence) < 1.0` over all its output.

### 2.4 Cold start

A client with no feedback is scored by the prior model (version 0). That model learned its weights
from labelled synthetic data; nothing in it is hand-set. The result passes through the same
`finalise` ceiling. With D4 as recommended, nothing auto-approves until the client's own model
passes evaluation. "No history" therefore always means *more* review, never a high default.

### 2.5 Routing

A mapping proposal is auto-approved only if **all** of these hold. Otherwise it waits for a person.

1. confidence ≥ `mapping.auto_approve` (seed 0.90, from today's `thresholds.yaml`);
2. the margin to the same source column's runner-up is ≥ `mapping.min_margin` (seed 0.08, from
   IMAP's `best_vs_second_margin`, `src/agent.py:21`). Near-ties go to a person even with a high
   score. This is how the ambiguous dataset is routed;
3. risk is low (the existing rule in `review.py:98`);
4. per D4, the client's own model has passed evaluation.

The reviewer sees the confidence, the margin, the model version, and the per-feature contributions
(coefficient × value, which logistic regression makes exact).

### 2.6 Feedback loop

- **Tables (client project, `mapping` schema):**
  - `proposals(proposal_id, run_id, source_table, source_column, target_table, target_column,
    features jsonb, confidence, margin, model_version_id, routed_to, created_at)`. Every proposal
    records the model version that scored it, so a reviewer can always see which one.
  - `feedback(feedback_id, proposal_id, run_id, decision, chosen_target, features jsonb,
    model_version_id, reviewer, decided_at)`. It is append-only (same trigger as the audit log).
  - `model_versions(model_version_id, parent_version_id, kind, feature_set, coefficients jsonb,
    training_snapshot jsonb, metrics jsonb, status, trained_at, promoted_at)`.
    `training_snapshot` holds the feedback id range, the row count per label, a SHA-256 of the
    training rows, and the prior version and weight.
- **What a decision means.** Approve gives the proposed pair label 1. Reject gives it label 0.
  Modify ("map it to X instead") gives the proposed pair label 0 and the chosen pair label 1, with
  the chosen pair's features computed and stored then.
- **When feedback is written.** It happens in the same transaction as the review decision and the
  audit event, so all three exist together or none do.
- **Retraining trigger.** A worker job runs when there are at least `mapping.retrain.min_new_feedback`
  new feedback rows since the last version (**new**, seed 20), and also on a schedule
  (`mapping.retrain.schedule`, **new**, seed nightly). It needs at least `mapping.retrain.min_per_class`
  of each label (**new**, seed 10).
- **Promotion.** A new version becomes active only if its hold-out log loss is no worse than the
  active version's on the same hold-out (`mapping.promotion.max_logloss_increase`, **new**, seed 0.0)
  and its ECE is within `mapping.promotion.max_ece` (**new**, seed 0.1). Otherwise it stays
  `candidate`. Every version is kept, and rollback is a config change that is audited.

### 2.7 The retraining test (section 4.2 of your brief)

`tests/mapping/test_learning_loop.py`, on the synthetic ambiguous dataset (section 5.1), seed fixed:

1. Batch 1: score proposals with version 0 and record their confidences.
2. A simulated reviewer uses the generator's answer key: approve correct pairs, reject wrong ones,
   modify where the top choice is wrong.
3. Retrain, and assert that a new version was created, evaluated, promoted and recorded with metrics.
4. Batch 2: new tables generated from a different seed, with the same kinds of column pairs.
   Score them with the new version.
5. Assert:
   - the mean confidence of clearly-correct pairs went **up**;
   - the confidence of ambiguous pairs **changed**, with wrong-ambiguous pairs going **down**;
   - every proposal names the model version that scored it;
   - no confidence reached 1.0.
6. Control: the same test against a frozen model must **fail** the change assertions. This proves
   the test can tell a static model from a learning one.

---

## 3. DQ: per-client config, a real score, inferred rules

### 3.1 Every audited DQ value becomes a config key

| Audit ref | Becomes | Seed |
|---|---|---|
| `assessment_first_pipeline.py:243` | `quality.severity.missing_high_share` | 0.10 |
| `:244, 250, 253, 256, 259, 267, 275, 280, 484` | `quality.severity.by_issue` (issue type → severity) | today's labels |
| `:255`, `default_cleaning.py:109` | `quality.phone.min_digits`, `max_digits` | 7, 15 |
| `:271` | `quality.uniqueness.min_rows` | 20 |
| `:274` | `quality.uniqueness.near_unique_ratio` | 0.95 |
| `:517` | `quality.report.column_issue_null_pct` | 10 |
| `:402-416`, `default_cleaning.py:477-508` | `quality.vocab.rule_phrases` | today's phrase lists |
| `:764` | `quality.llm.fallback_failure_share` | 0.5 |
| `:792`, `:363` | `quality.llm.batch_size`, `quality.llm.sample_values` | 20, 6 |
| `default_cleaning.py:14-20` | `quality.vocab.null_tokens`, `true_tokens`, `false_tokens` | today's sets |
| `:25`, `:27-28` | `quality.vocab.currency_symbols`, `quality.vocab.punctuation_map` | today's |
| `:30`, `:31` | `quality.detect.type_share`, `quality.detect.numeric_share` | 0.8, 0.8 |
| `:42` | `quality.detect.sample_size`, `quality.detect.seed` | 1000, 0 |
| `:120` | `quality.phone.formatted_share` | 0.3 |
| `:148` | `quality.detect.date_numeric_share` | 0.5 |
| `:160`, `:163` | `quality.category.min_values`, `max_distinct`, `max_distinct_share` | 5, 20, 0.05 |
| `:170-172` | `quality.detect.precedence` | today's order |
| `:335` | `quality.dates.output_format`, `output_format_with_time` | ISO |
| `:493-494` | `quality.vocab.date_patterns` | today's 6 |
| `:130, 133` (month ≤ 12), `:222`, sandbox lists | named constants in code (class X) | n/a |

Because the seeds equal today's values, **the DQ characterisation goldens must stay green
unchanged**. That is the test that the move changed nothing.

### 3.2 A quality score, with per-client weights

There is no score today (audit finding 1). New, deterministic, no LLM:

- `quality.severity_weights` = `{critical: 4, high: 2, medium: 1, low: 0.5}` (**new**, your values).
  No issue type maps to `critical` by default; a client can map one.
- For each dimension *d*, let *C_d* be every check that ran (column × check type), each checking
  *n_c* values with *a_c* failures at severity *s_c*:
  `score_d = 100 × (1 − Σ w(s_c)·a_c / (w_max · Σ n_c))`, where `w_max` is the largest configured
  severity weight. Checks that found nothing still count in the denominator.
- `overall = Σ W_d·score_d / Σ W_d` over dimensions with at least one check.
  `quality.dimension_weights` = 1 each (**new**; equal, like the legacy `kpi_executor`).
- The score is stored with the config version used, so a past score can always be recomputed.

### 3.3 Inferred rules from profiling, always reviewed

A profiling step proposes candidate rules from the data itself. Each becomes a review item at
gate **G4** with kind `quality.rule.inferred`. That kind is listed in `review.never_auto_approve`,
so it **is never auto-approved**, whatever its confidence.

| Candidate | Proposed when | Config (seed) |
|---|---|---|
| `not_null` | null rate ≤ `quality.infer.not_null_max_null_rate` and rows ≥ `quality.infer.min_rows` | 0.01, 30 (**new**) |
| `range` | numeric column; bounds = observed quantiles `quality.infer.range_quantiles` | 0.005, 0.995 (**new**) |
| `allowed_values` | column is a category (3.1); set = observed values | reuses category keys |
| `unique` | uniqueness ratio ≥ `quality.uniqueness.near_unique_ratio` | 0.95 |
| `pattern` | one value shape covers ≥ `quality.infer.pattern_min_share` of values | 0.8 (**new**) |
| `type` | detected type (email, date, …) | reuses detection keys |

Each proposal shows its evidence: the share of rows that already conform, the observed min and max
or value set, and a sample of the values that would fail. An approved rule is stored in
`quality.rules` with `origin = inferred`, `approved_by` and `run_id`. Rejected candidates are
remembered, so the same rule isn't proposed again unless the data changes.

### 3.4 Cleaning proposals: confidence from the client's own decisions (D5)

A cleaning rule (e.g. "standardise dates" on a date column) has no model score. Its confidence for a
client is the posterior mean of that client's acceptance rate for the rule, Beta-Binomial with prior
`quality.cleaning.acceptance_prior` = (1, 1) (**new**, i.e. 0.5 with no history). It passes through
the same ceiling function (`quality.cleaning.confidence_ceiling`, seed 0.97).

A rule is eligible for auto-approval only if the confidence is ≥ `quality.cleaning.auto_approve`
(**new**, seed 0.95) **and** the client has decided it at least `quality.cleaning.min_decisions`
times (**new**, seed 20). Row removals and custom-rule changes are high risk and always go to a person.

### 3.5 Unchanged

- The append-only audit log: trigger blocks UPDATE, DELETE and TRUNCATE; hash chain. Tests stay.
- "Decide every pending item before continuing": a stage cannot advance while its gate has pending
  items. Unchanged, and now checked per client.

---

## 4. Per-client storage on Neon

### 4.1 Control plane

It's a separate database, `edaip_control`, on the platform Postgres. It holds **no client data**.

- `tenant(client_id, slug, backend, neon_project_id, region, status, created_at)`
- `tenant_secret(client_id, connection_uri_encrypted, rotated_at)`. Fernet-encrypted
  (`app.core.security`) and never logged (`app.core.redaction`).
- `tenant_schema(client_id, schema_name, created_at, created_by_run_id)`. This records the order
  schemas appeared, which is the source for `docs/NEON_SCHEMA_MAP.md`.
- `config_default`, `client_config` (section 1.1), and the platform audit log for provisioning and
  config changes.

### 4.2 Provisioning a client (`neon` backend)

1. On a client's first data, look up `tenant`. If it exists, reuse it; never create a second project.
2. If it doesn't, check `NEON_API_KEY`. If it is missing, raise
   `TenancyConfigError("NEON_API_KEY is not set; cannot create a Neon project for client <slug>")`.
   Nothing is skipped silently.
3. Check the plan limits stored in config (`tenancy.neon.max_projects` and others, read from Neon's
   current documentation at implementation time). If the next client would exceed them, refuse
   with a clear message.
4. Create the project through the Neon API (v2, `POST /projects`, name `edaip-<slug>`, region from
   config). Use only the default branch, so no extra branches count against limits. Store the
   project id and the encrypted connection URI.
5. In the new database, create `governance` (D3): the review queue, audit log, catalog and run
   registry, with the append-only triggers.

A crash between steps 4 and 5 is recovered on the next run: the project is found by name through the
API, then step 5 runs again. Every step is idempotent.

### 4.3 Schemas, created on first use

| Schema | Layer | Created at | Tables (examples; real names come from the source) |
|---|---|---|---|
| `governance` (D3) | — | provisioning | `review_item`, `audit_event`, `catalog`, `run` |
| `ingestion` | Bronze, immutable | first successful ingest | `runs`, `raw_<source>` (UPDATE/DELETE blocked), OCR output as `raw_<document>` |
| `quality` | — | first profiling run | `profiles`, `assessments`, `scores`, `rules`, `rule_candidates` |
| `cleaning` | Silver | first **approved** cleaning run | `runs`, `<source>_v<n>` (a new table per version), `changes` |
| `mapping` | — | first mapping proposal run | `proposals`, `feedback`, `model_versions` |
| `warehouse` | Gold | first **approved** warehouse load | `<entity>` tables, `loads` |
| `reporting` | reads Gold | first grounded report | `reports`, `stored_queries`, `results` |

- **Created on first use.** Each phase calls `ensure_schema(client, phase)`: `CREATE SCHEMA IF NOT
  EXISTS`, then that phase's migrations, which check the current state before applying. It records
  `tenant_schema` only the first time. Running a pipeline twice creates nothing new.
- **Catalog.** `governance.catalog(schema_name, table_name, source_name, layer, run_id, created_at,
  columns jsonb)`. Every table a phase creates is registered here, so later phases look up what
  exists instead of assuming a fixed list.
- **`run_id`.** A UUID made at ingestion, stored on every row of every table in every schema, and on
  every review item and audit event. `mapping.proposals` → `run_id` → `ingestion.runs` traces any
  proposal to its exact ingestion run. Reconciliation queries join on it.
- **Isolation.** Clients never share a project (`neon`) or a database (`local`). Phases never share
  a schema. A test checks both (section 6).

---

## 5. Test data

### 5.1 Synthetic generator (`packages/synthetic`, uses Faker)

- **Input:** a seed, a domain spec (customers, orders, products, payments), a severity level, and the
  rates of each injected problem.
- **Output:** source tables, a target schema, an **answer key** for the mappings, and a **label
  table** for the quality problems (row, column, issue type).
- **Injected problems, all labelled:**
  - exact and near duplicates
  - nulls and null placeholders
  - out-of-range values
  - inconsistent casing and spacing
  - type mismatches (text in numeric columns, bad dates)
  - renamed columns: synonyms, abbreviations, case and prefix changes (`CUST_EMAIL` ↔ `customer_email_address`)
- **Datasets:**
  - **Clean-answer set:** correct mappings and the expected quality findings are known. The expected
    score is computed from the labels with the section 3.2 formula, so the test compares detection
    against the truth, not the code against itself.
  - **Ambiguous set:** near-duplicate names mapping to different targets (`ship_date` / `shipped_at`
    vs `order_date`; `billing_postcode` vs `shipping_postcode` with overlapping values; `net_amount`
    vs `gross_amount` with overlapping ranges). Correct routing means *to a person*.
  - **Prior-training corpus:** many generated schema pairs, different seeds from the test sets.

### 5.2 Kaggle: Olist Brazilian E-Commerce

- Download with the Kaggle API into git-ignored `/data/external/olist/`, never committed.
  Licence: CC BY-NC-SA 4.0 (non-commercial). It is recorded with the source, as the web-collection
  rule requires.
- **For DQ:** all files as they come: missing product attributes and review texts, category names
  in Portuguese with a separate translation table, misspelt column names (`product_name_lenght`).
  I'll check on download whether its dates really vary in format. If they are uniform, I'll say so
  in the test report; date-format problems are covered by the synthetic sets.
- **For mapping:** a hand-written target warehouse schema (`dim_customer`, `dim_seller`,
  `dim_product`, `fact_order_item`, `fact_payment`, `fact_review`) with deliberately different
  naming. It comes with an answer key in `tests/fixtures/olist/answer_key.csv` that **you review**.
  Olist has real ambiguity for this: `customer_zip_code_prefix`, `seller_zip_code_prefix` and
  `geolocation_zip_code_prefix` share values; `customer_id` vs `customer_unique_id`.
- **No substitution planned.** If inspection shows Olist can't exercise something, I'll add one
  justification paragraph here before changing anything, as you asked.

---

## 6. Test matrix (for `docs/TEST_REPORT.md`)

Run DQ and mapping on (a) Olist, (b) the clean-answer set, (c) the ambiguous set, for two test
clients (`acme-test`, `globex-test`) with **different configs**: client 2 gets a different
auto-approve threshold and ceiling, so no assertion can rely on a value baked into the test.

| Assertion | How |
|---|---|
| No confidence equals 1.0 | `max` over every confidence produced < 1.0; the report prints min, median, max and the 10 highest per dataset |
| Threshold routing | for each proposal: `auto_approved` ⇔ (confidence ≥ the *client's configured* threshold ∧ margin ≥ min_margin ∧ low risk ∧ D4 condition); the threshold is read from config inside the test |
| Ambiguous set goes to people | no ambiguous-set proposal auto-approved |
| Clean set is right | mapping top-1 accuracy and the quality findings/score against the answer key |
| Schemas on first use | after each phase, the schema list equals exactly the phases reached; re-running adds nothing |
| Isolation | client A's connection cannot see client B's schemas; no table holds rows with two `client_id`s |
| `run_id` lineage | every row in every phase schema has a `run_id` that exists in `ingestion.runs` |
| Learning loop | the section 2.7 test passes, and its frozen-model control fails as expected |
| Audit log is append-only | UPDATE, DELETE and TRUNCATE on `governance.audit_event` raise, per client |

Pytest markers: `neon` (needs `NEON_API_KEY`), `kaggle` (needs the dataset). CI runs everything else
on the `local` backend. The report records which markers ran, where, and the actual confidence numbers.

---

## 7. Effect on the characterisation tests

- **DQ goldens:** must stay green unchanged (3.1).
- **Mapping goldens:** the feature-level golden (13 IMAP features on the fixture) is kept for the
  features that are kept. The `match_score` golden **will fail on purpose**, because it pins the old
  0.6/0.25/0.15 blend and the old model, which this plan replaces. I will not regenerate it. I will
  retire it in a separate commit and explain why in `docs/PROVENANCE.md`. **Your approval of this
  plan approves that retirement.**

## 8. Order of work (separate commits on branch `phase-2-dq-imap`, tests before each commit)

1. Config registry with seeds; DQ literals moved; DQ goldens still green.
2. Quality score (3.2) and inferred-rule proposals (3.3).
3. Synthetic generator with answer keys.
4. Mapping features, prior model, `finalise` ceiling, routing; retire the old score golden.
5. Tenancy: control plane, `local` backend, schema-on-first-use, catalog, `run_id`, governance
   schema. Then the `neon` backend, **once the key is set**.
6. Feedback tables, retraining job, promotion, the section 2.7 test.
7. Olist download (**once Kaggle credentials are set**) and answer key for your review.
8. Full matrix; `docs/TEST_REPORT.md`, `docs/NEON_SCHEMA_MAP.md`, and a before/after list of every
   replaced literal.

### 8.1 Status (2026-12-08)

Steps 1–8 are done on `phase-2-dq-imap`, except the `neon` backend against the live API (needs
`NEON_API_KEY` and D6). Results: `docs/TEST_REPORT.md`, `docs/NEON_SCHEMA_MAP.md`,
`docs/REPLACED_LITERALS.md`. Deviations from this plan, each explained in the test report:

- Section 2.7: the learning test uses a client with coded field names, because with ordinary names
  the prior already fits the synthetic data and feedback cannot improve it measurably; the
  "decoys of ambiguous columns go down" assertion became "log loss on batch 2 goes down".
- Feedback stores every candidate's features, and after approve/modify the other candidates are
  recorded as implied negatives; the prior's weight `k/(k+n)` counts decisions, not rows.
- `propose_mappings` refuses a run without an ingestion record (lineage).

## 9. Risks

- **Neon Free-plan limits** may allow only a few clients. Provisioning refuses clearly when full.
  The local backend has no such limit.
- **Client data leaves the machine** on the `neon` backend. That is expected, but it differs from the
  local-first default, so it is a per-deployment setting.
- **A logistic model on few labels:** that's why there are the prior, the promotion gate and D4.
- **Seeds for new values** (marked **new**) are judgment calls. They are config, so they can change
  without code changes.

---

## Approval

| Item | Decision | Date |
|---|---|---|
| Audit (DQ_IMAP_AUDIT.md) | approved ("start with the next phases at one go") | 2026-12-08 |
| This plan | approved, same message | 2026-12-08 |
| D1–D5 | the recommendations, taken as approved with the plan | 2026-12-08 |
| D6 (Neon region and plan) | **open**: needed before the `neon` backend is run against Neon | |
| Retiring the old `match_score` golden (section 7) | approved with the plan | 2026-12-08 |
