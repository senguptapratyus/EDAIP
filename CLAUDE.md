# EDAIP v2 – working notes for Claude

Enterprise Data & AI Intelligence Platform. Topic → open data → OCR → validate/clean (human approval) →
map/combine → load to the user's warehouse → analysis, dashboard, grounded chatbot.

Read first: `docs/INTEGRATION_NOTES.md` (approved Step 0 plan), `docs/TASKS.md` (current status).

## Rules that are never relaxed

- AI proposes; a person or a fixed rule approves. No AI feature changes data directly. Every stage writes
  proposals to the one review queue (`review_item`, gates G1–G10 in `configs/gates.yaml`) and every action to
  the one append-only, hash-chained audit log (`audit_event`; a DB trigger blocks UPDATE/DELETE/TRUNCATE).
  Appliers must call `review.require_approved()` before changing anything.
- Medallion: Bronze raw + immutable; Silver = new version per cleaning run; Gold = analysis-ready.
  Dashboards, reports and chat read Gold only.
- The LLM never calculates numbers; report numbers come from stored queries checked by a validator.
- Chat: SELECT-only text-to-SQL on allow-listed Gold tables, parsed and validated first; change requests
  become review items.
- **No local LLM** (user decision 2026-12-08). LLM = optional hosted OpenAI-compatible API (`configs/llm.yaml`,
  Groq by default, key in `GROQ_API_KEY`). Everything must work with the key unset.
- Free/local first: PostgreSQL, MinIO, Redis, PaddleOCR with Tesseract fallback. Outside accounts are optional.
- Web collection: robots.txt, rate limits, record licences, skip forbidden sources, flag personal data.
- No secrets in the repo, logs or audit log. Credentials are Fernet-encrypted at rest (`app.core.security`);
  logs and audit details pass through `app.core.redaction`.
- No Streamlit, Gradio or Dash for the main UI.
- Never modify `E:\LR 1\DQ_Validator` or `E:\LR 1\IMAP-clean`. Copy into `packages/*/vendored` with provenance
  (`docs/PROVENANCE.md`). DQ_Validator's `.env` holds a live Neon password: never read, copy or print it.
- Fake or public data only in tests.

## Layout

- `backend/` FastAPI modular monolith (`app/api`, `core`, `models`, `services`, `repositories`, `workers`), Alembic.
- `packages/data_quality`, `packages/mapping` – adapters around code copied from the original projects.
- `configs/` – YAML thresholds (mapping 0.90, OCR 0.80), gates, LLM. Validated at startup.
- `frontend/` – Next.js 16 App Router, Tailwind 4, shadcn/ui, TanStack Query/Table v9/Virtual, Recharts.
  Next 16 differs from older versions: read `frontend/node_modules/next/dist/docs/` before using an API.
- `infrastructure/` – compose file and Dockerfiles. Root `compose.yaml` includes it (project name `edaip`).

## Commands

```bash
uv run python scripts/init_env.py          # once: writes .env with random credentials
docker compose up --build -d               # UI :3000, API :8000/docs, MinIO console :9001 (127.0.0.1 only)

uv run ruff check . && uv run ruff format --check . && uv run mypy backend/app scripts packages/ingestion/edaip_ingestion packages/ocr/edaip_ocr
uv run pytest -m "not integration"         # unit
uv run python scripts/test_integration.py  # integration, against the compose Postgres/Redis (uses .env)
sh scripts/check_in_docker.sh unit|integration  # same checks in a container, when host Python is blocked
uv run python scripts/export_openapi.py    # then: cd frontend && npm run gen:api
uv run python scripts/write_test_report.py # after the integration tests: TEST_REPORT, NEON_SCHEMA_MAP, REPLACED_LITERALS

cd frontend && npm run lint && npm run typecheck && npm test && npm run tokens:check && npm run build && npm run smoke
cd frontend && npm run storybook            # :6006; npm run build-storybook for a static build
```

## Gotchas

- This machine's Windows Application Control can block `.venv\Scripts\python.exe` (os error 4551) and Next's
  SWC binary. Don't work around the policy: run backend checks with `scripts/check_in_docker.sh`.
- `bronze_object` and `ocr_field` have DB triggers (migration 0002): Bronze rows can't be deleted or have their
  identity changed (only `excluded` and preview facts may change); OCR readings can't be overwritten.
  `test_migrations_match_the_models` fails if a model and the migrations drift.

- Windows: use `127.0.0.1`, not `localhost`, for local services. `localhost` resolves to `::1` first, Docker binds
  IPv4 only, and psycopg's connect wait on Windows never notices the refusal (hangs).
- MinIO is built from source (`infrastructure/docker/minio.Dockerfile`); public images are no longer published.
- UI: tokens only in `frontend/src/styles/tokens.css` (no hex in components); brief in `docs/design/BRIEF.md`;
  sample data for every screen in `src/lib/sample/harbour-mutual.ts`; tabs ready/planned in `src/lib/feature-flags.ts`.
- `.gitignore` patterns without a leading `/` match at any depth, and Tailwind skips git-ignored files.
- Next dev on 127.0.0.1 needs `allowedDevOrigins` (set); without it the client never hydrates.
- Hydration: use `useQuery` from `lib/api/hooks` (pending until hydrated), `<Time>` for dates, `APP_LOCALE` for Intl.
- TanStack Table is v9: register features with `tableFeatures(...)`, use `useTable`, column type `TableColumn<T>`
  from `components/data/data-table.tsx`.
- `npm run typecheck` runs `next typegen` first (global `LayoutProps`/`PageProps` types).
- Integration tests drop and recreate `<db>_test` each session.
- Copied code (`packages/*/vendored`) is changed only with an `# EDAIP:` comment and a line in
  `docs/PROVENANCE.md`. `tests/characterisation` compares it with golden outputs recorded from the
  original code; a failing golden test means behaviour changed. Explain it, don't regenerate it away.
- Mapping v2 is a logistic regression stored as JSON (`edaip_mapping/models/prior_v0.json`), rebuilt by
  `uv run python scripts/train_mapping_prior.py`. Every confidence goes through `confidence.finalise`
  (ceiling 0.97, never 1.0). No pickles.
- Config: every tunable is a key in `configs/defaults/*.yaml` (value, reason, source, bounds, override policy),
  read through a lookup (`ConfigStore` in production, `SeedLookup` in tests). A missing key raises; no fallbacks.
  Control plane DB `edaip_control`: `python -m app.core.control_db` (migrations in `alembic_control`).
- Tenancy: one database (local) or Neon project per client; schemas created on first use per phase; every phase
  row has a `run_id` from `ingestion.runs`. Live Neon needs `NEON_API_KEY` (fails clearly without it).
- Olist test data: download with the Kaggle API into `data/external/olist/` (git-ignored, CC BY-NC-SA 4.0);
  tests with marker `kaggle` skip without it. Never fabricate rows in its place.
- pandas 3 pitfalls found so far: text columns are `str` not `object` dtype; `to_datetime(format='mixed',
  dayfirst=True)` swaps day/month in ISO dates; `astype(str)` keeps missing values as NaN (add `.fillna("")`).
  Check for these in any copied pandas code.

## Working agreements

Small commits with clear messages on a `phase-N` branch; run the tests before each commit; tests for new logic;
keep this file and `docs/TASKS.md` current; ask when a decision is the user's; say plainly what doesn't work.
