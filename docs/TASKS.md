# Task list

Status of the plan in `docs/INTEGRATION_NOTES.md` §6. ✅ done and verified · 🔶 done, not fully verified · ⬜ not started.

## Phase 0: skeleton (branch `phase-0`)

| # | Task | Status | Notes |
|---|------|--------|-------|
| 1 | git, `.gitignore`, `.env.example`, `CLAUDE.md`, `docs/TASKS.md`, `docs/PROVENANCE.md` | ✅ | |
| 2 | uv workspace, Python 3.12, pinned deps, ruff, mypy | ✅ | `uv.lock` |
| 3 | FastAPI app, `/api/v1/health` (DB, MinIO, Redis), settings, JSON logs with redaction | ✅ | |
| 4 | PostgreSQL + Alembic: `dataset`, `dataset_version`, `review_item`, `audit_event` | ✅ | `source` table moved to Phase 1 task 2, where it is first used |
| 5 | Review + audit services and API, typed reason for high risk | ✅ | 29 unit + 15 integration tests |
| 6 | Compose: postgres, minio, redis, backend, worker, frontend; healthchecks | ✅ | Ollama profile dropped (no local LLM). MinIO built from source |
| 7 | Frontend shell: tokens, light/dark, 16 tabs, top bar, Review Center everywhere | ✅ | Superseded by the UI design track below |
| 8 | Design-system page `/design-system` | ✅ | **Waiting for approval before more screens** |
| 9 | OpenAPI → TypeScript client + up-to-date check | ✅ | `scripts/export_openapi.py --check` |
| 10 | CI: ruff, mypy, pytest, eslint, tsc, vitest, route smoke test | 🔶 | Written; not yet run on GitHub (no remote). Smoke test uses fetch, not Playwright |
| 11 | Characterisation, DQ: fake fixtures, golden outputs from the original code | ✅ | 8 golden files, pandas 2.2.3 |
| 12 | Characterisation, mapping: golden `score_candidates` output | ✅ | 230 candidates from fake tables, original code + model |
| 13 | Copy DQ core into `packages/data_quality` with provenance + pandas fix | ✅ | 2 pandas-3 bugs fixed (dtype, ISO date swap); goldens pass on pandas 3.1.2 |
| 14 | Copy IMAP core into `packages/mapping` with provenance | ✅ | Scores match to 1e-9; model hash-checked; Linux check in the backend image |
| 15 | `DQService` / `MappingService` adapters + tests | ✅ | Proposals for G5/G6; mapping routed by `thresholds.mapping.auto_approve` |
| 16 | `dq_rules.yaml`, `mapping.yaml` with startup validation | 🔶 | `mapping.yaml` done and validated. `dq_rules.yaml` moves to Phase 2 (custom assessment settings): the DQ thresholds are module constants in the copied code |

## UI design track (docs/design/BRIEF.md)

| # | Task | Status | Notes |
|---|---|---|---|
| D0 | Design brief | ✅ | Approved 2026-12-08 with recommended options (sidebar regroup, IBM Plex, teal, Harbour Mutual sample) |
| D1 | Tokens in `src/styles/tokens.css`; contrast checker | ✅ | 120 pairs pass AA in both themes (`npm run tokens:check`, `docs/design/contrast.md`) |
| D2 | shadcn/ui restyled through tokens (focus ring, radii, density, z-index, shadows) | ✅ | Fixed: components imported an unrelated npm package `cn` |
| D3 | New components: layer chip, stepper, score gauge, dimension bars, sparkline, diff viewer, SQL block, drawer, kbd, time, states | ✅ | |
| D4 | Sidebar regrouped (14 entries, numbered stages), feature flags, redirects for old routes | ✅ | `/admin`→`/settings`, `/dashboard`→`/reports`, `/conversion`→`/cleaning` |
| D5 | Design-system page rebuilt on Harbour Mutual sample data | ✅ | **Waiting for approval** (screenshots light + dark) |
| D6 | Storybook with stories for every component state, a11y addon | 🔶 | Builds; stories written. Story-level a11y/interaction runs not yet in CI |
| D7 | Prettier, pre-commit hook | 🔶 | lefthook installed (ruff, eslint, contrast). Prettier adoption pending as one formatting commit |
| D8 | Playwright e2e + axe + visual regression; Lighthouse CI budgets | ⏳ | Screenshot script exists (`npm run screenshots`); comparison and budgets not set up |
| D9 | Docs: TOKENS, COMPONENTS, MOTION, COPY, ADRs, CHANGELOG | ⏳ | Only BRIEF.md and contrast.md so far |
| D10 | Reference screen: Quality tab | ✅ | Built with ScoreGauge, DimensionBars, TrendLine, failed-rules DataTable + rule drawer, plain-English rule tester, and G4 proposal flow |
| D11 | Demo mode, command palette over datasets, shortcuts help overlay | ✅ | Harbour Mutual workspace store (`src/lib/workspace.ts`), TopBar dataset switcher, `Ctrl+K` dataset/action search, `?` shortcuts dialog, Review Center `J`/`K`/`A`/`R` |
| D12 | Stage workspaces 1–10 (Discover through Chat) | 🔶 | Full interactive UI across all 10 stages backed by Harbour Mutual demo workspace; live DB/MinIO persistence arrives with backend Phases 1–9 |

## Phase 1: ingestion to Bronze

Not started. See `docs/INTEGRATION_NOTES.md` §6.

## Phase 2: dynamic DQ and IMAP (branch `phase-2-dq-imap`, plan `docs/DQ_IMAP_PLAN.md`)

| # | Step | Status | Notes |
|---|---|---|---|
| 1 | Config registry (seeds + per-client overrides in the control plane), DQ literals moved | ✅ | `configs/defaults/*.yaml`, `app.core.config_store`; goldens unchanged |
| 2 | Quality score (severity weights 4/2/1/0.5) and inferred rules (always reviewed) | ✅ | `edaip_dq.score`, `edaip_dq.infer` |
| 3 | Synthetic generator with answer keys | ✅ | `packages/synthetic` (Faker) |
| 4 | Mapping v2: signals, logistic prior as JSON, ceiling 0.97, routing with margin and D4 | ✅ | v1 and its pickle retired |
| 5 | Tenancy: control plane, local backend, schema on first use, catalog, `run_id` | ✅ | `NeonBackend` unit-tested with a mocked API only |
| 6 | Feedback, retraining, promotion, learning test | ✅ | worker jobs `retrain_mapping`, `retrain_all_due` |
| 7 | Olist (Kaggle) test set | ✅ | answer key awaits your review |
| 8 | Test matrix, reports | ✅ | `docs/TEST_REPORT.md`, `docs/NEON_SCHEMA_MAP.md`, `docs/REPLACED_LITERALS.md` |

Open: live Neon (needs `NEON_API_KEY` and decision D6: region and plan); scheduling `retrain_all_due`
nightly (the job exists, no scheduler is wired); the review UI still reads demo data.

## Known gaps

- Mapping quality is now measured (`docs/TEST_REPORT.md`): top-1 1.00 on the clean synthetic set,
  0.94 on Olist, 0.84 on the ambiguous set (all misses stay with a person).

- No authentication yet: the reviewer name is typed in the UI and stored in the browser. Planned before any
  shared deployment.
- Fixed 2026-12-08: the root `.gitignore` rule `data/` also hid `frontend/src/components/data/`, so the
  data table was never committed in Phase 0 and Tailwind skipped scanning it. Now `/data/`.
- Review gates G1–G10 are provisional (the plan document with the official gate list was not provided).
