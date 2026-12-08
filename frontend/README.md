# EDAIP frontend

Next.js (App Router) + TypeScript + Tailwind + shadcn/ui. The main interface for EDAIP; no Streamlit, Gradio or Dash.

## Run

```bash
npm ci
npm run dev            # http://localhost:3000, calls the API through /api -> http://localhost:8000
```

The backend must be running (`docker compose up` from the repository root, or `uv run uvicorn app.main:app` in `backend/`).
Set `BACKEND_INTERNAL_URL` if the API is somewhere else; it is read at build/dev start.

## Checks

```bash
npm run lint
npm run typecheck      # generates route types, then tsc
npm test               # vitest (jsdom)
npm run build
npm run smoke          # with the app running: every route answers 200, unknown paths 404
```

## API client

Types come from the FastAPI OpenAPI schema, never written by hand:

```bash
uv run python ../scripts/export_openapi.py   # writes openapi.json
npm run gen:api                               # writes src/lib/api/schema.d.ts
```

## Where things are

- `src/app/(shell)/` – every tab; unbuilt tabs render `PlannedPage`
- `src/app/(shell)/design-system/` – live design-system reference
- `src/app/globals.css` – colour, radius, shadow and motion tokens (light + dark)
- `src/components/` – shell, status, review, data table, charts, feedback states
- `src/lib/nav.ts` – the tab list (labels, groups, phases, review gates)
