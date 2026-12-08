# EDAIP front-end design brief

Status: **approved** 2026-12-08 ("start working"), with the recommended option for every decision in section 8.

Library: the interface uses **shadcn/ui** (Radix-based components copied into `frontend/src/components/ui`,
which we own and edit) on **Tailwind CSS 4** and **Next.js 16**. It is already installed through the shadcn
CLI (`components.json`, style `radix-nova`). No other UI framework will be added.

## 1. Users and tasks

People use EDAIP to decide whether they can trust data. Every screen should answer three questions:
what is this, what state is it in, and what do I need to do?

### Data steward (owns quality and approvals)

| # | Task | Screens |
|---|---|---|
| 1 | Clear the review queue: approve, reject or escalate proposals with a reason | Review Center |
| 2 | Judge a quality finding: which rule failed, how many rows, a sample of those rows | Quality, Review Center |
| 3 | Check a cleaning proposal before and after, then approve it into a new Silver version | Cleaning, Review Center |
| 4 | Confirm or correct low-confidence column mappings | Mapping, Review Center |
| 5 | Find out who approved a change and when | Audit Log, dataset history |

### Data engineer (moves the data)

| # | Task | Screens |
|---|---|---|
| 1 | Bring in files or database tables and check they landed unchanged in Bronze | Ingestion |
| 2 | Find and approve open-data sources, with licence and robots.txt status visible | Discover |
| 3 | Build and run a pipeline, and check row counts reconcile | Pipelines |
| 4 | Test a warehouse connection and load Gold tables | Warehouse |
| 5 | Find out why a job failed and run it again | Pipelines, Home, Admin |

### Analyst (works with Gold data)

| # | Task | Screens |
|---|---|---|
| 1 | Find an analysis-ready dataset and see where it came from | Home, Warehouse, dataset page |
| 2 | Build a dashboard from Gold tables and preview it | Dashboard |
| 3 | Ask a question in chat and see the SQL that answered it | Chat |
| 4 | Draft a report whose numbers come from stored queries | Reports |
| 5 | Ask for a data correction, which goes to review instead of being applied | Chat, Review Center |

### Executive (reads, rarely edits)

| # | Task | Screens |
|---|---|---|
| 1 | See whether key datasets are current and trustworthy, at a glance | Home |
| 2 | Read a published report or dashboard | Reports, Dashboard |
| 3 | Ask a plain-language question about the numbers | Chat |
| 4 | See what is waiting on whom | Home, Review Center (read-only) |
| 5 | Approve a high-risk change when asked to | Review Center (also on a phone) |

## 2. Personality

| Adjective | In practice |
|---|---|
| **Trustworthy** | Every number shows where it came from (layer, version, query, time of refresh). Nothing changes without an approval being visible. Risky actions look different from routine ones. |
| **Precise** | Monospace for identifiers, SQL and values; tabular numbers; exact counts ("1,284 rows", not "many rows"); units on every figure; dates in one format. |
| **Quiet** | Off-white paper, thin rules, one accent colour, little motion. Emphasis is saved for the one thing on each screen that needs a decision. |

The reference is a well-kept ledger or a lab notebook: ruled lines, clear columns, marginal notes, a stamp
when something is signed off. Not a game, not a sales page, not a cockpit.

## 3. Visual identity

**Central idea: the medallion layers as marks of provenance.** Bronze, silver and gold are small, consistent
accents that say which layer a dataset or table is in, like assay marks stamped on metal.

- Where they appear: a small layer chip (dot + word, e.g. `● Silver v3`) next to every dataset name; a 2px left
  rule on dataset rows and cards; the lineage line in the dataset header (Bronze → Silver v3 → Gold).
- Where they never appear: as backgrounds, buttons, chart series, status colours or large fills.
- Always with the word, never colour alone. The three tones are muted metals (not yellow, grey and orange)
  and are checked for contrast as text and as a 3:1 non-text mark in both themes.

Supporting choices:

- **Type:** IBM Plex Sans for the interface and IBM Plex Mono for identifiers, SQL and numbers (both free,
  OFL, self-hosted). Plex has a technical, engineered character that fits a ledger, and the two share
  metrics. This replaces Inter, which is the most common default. Alternative if you prefer something
  softer: Source Sans 3 + JetBrains Mono.
- **Colour:** warm off-white paper and deep slate ink in light mode; dark blue-grey and soft off-white in dark
  mode. One muted accent: the existing deep teal (used for the primary action, focus ring and links, nothing
  else). Status colours are muted (sage, ochre, brick, slate blue) and always come with an icon and a word.
- **Shape:** an 8px grid; small radii (4px controls, 6px panels, down from today's 12px), 1px rules instead of
  shadows; shadows only for things that float (menus, dialogs, drawers).
- **Signature details:** ruled table rows; a "stamp" treatment for approved items (reviewer, time, a short
  hash from the audit chain in mono); the stage tracker as a thin ruled line with ten marks.

## 4. Information architecture

### The path: ten stages, one per gate

| # | Stage | Gate | Output |
|---|---|---|---|
| 1 | Discover | G1 Source list and licences | approved sources |
| 2 | Ingest | G2 Landed data | Bronze (raw, unchanged) |
| 3 | Read scans (OCR) | G3 OCR fields | Bronze text and fields |
| 4 | Assess quality | G5 Cleaning actions (assessment preferences) | findings, no data changed |
| 5 | Clean | G5 Cleaning actions | new Silver version |
| 6 | Map | G6 Mappings and pipeline plan | approved column mappings |
| 7 | Combine (Pipelines) | G6 Mappings and pipeline plan | Gold tables |
| 8 | Load (Warehouse) | G7 Warehouse load | data in your warehouse |
| 9 | Report and dashboard | G8 Report, G9 Dashboard publishing | reviewed reports, published dashboards |
| 10 | Ask (Chat) | G10 Chatbot feedback | answers; feedback and change requests go to review |

Gates follow the plan (`docs/EDAIP_v2_Project_Plan.md` §7) since 2026-12-08. G4 (schema and types) belongs to
plan stage 4, Conversion, which has no page yet; it will sit in Cleaning (`/conversion` redirects there).

A dataset moves along this path. The stage tracker at the top of each stage page shows where the current
dataset is, and each stage page ends with one "Next: …" control.

### Sidebar

```
Home
Review Center          [12]   ← pending count, always visible

PREPARE DATA
 1 Discover
 2 Ingest
 3 Read scans
 4 Quality
 5 Cleaning
 6 Mapping
 7 Pipelines

DELIVER
 8 Warehouse
 9 Reports & dashboards
10 Chat

GOVERN
Audit log
Settings                        (was Admin)
```

Changes from the Phase 0 sidebar, for your decision:

- **Review Center moves to the top**, under Home, because it is the most-used screen for stewards.
- **Stages are numbered** and grouped as Prepare and Deliver, so the order of the path is visible.
- **Reports and Dashboard become one entry** with two tabs inside, since reports are reviewed at G8 and dashboards published through G9. (16 → 14 entries.)
- **Conversion stops being a tab** and becomes an "Export" action on any dataset version, because it is not a
  stage and has no gate.
- **Design system** stays out of the sidebar (reachable from the command palette and the footer).

### Top bar

Current dataset (name, layer chip, version) · stage tracker · Review Center button with pending count ·
command palette (Ctrl/Cmd + K) · theme · user. On a phone: dataset summary and Review Center only.

## 5. What we will avoid

From your checklist, plus what an audit of the Phase 0 UI found:

- Gradients, glowing blobs, neon borders, glassmorphism, a gradient on every card.
- Decorative icons or emoji. Lucide only, one stroke width (1.5), only where the icon carries meaning.
  *Found:* the Home "principles" section is an icon-heading-two-lines card grid. It will be removed or turned
  into plain text.
- Grids of identical rounded cards. *Found:* the Home stat tiles are four identical cards; they will become a
  single ruled summary row with one emphasised figure.
- Hero sections, centred marketing copy, taglines.
- Stock shadcn look. *Found:* Inter, 12px radius, default focus ring and default density are still close to
  stock. All four change.
- Lorem ipsum, "John Doe", random chart data. *Found:* the design-system page uses seeded random rows and
  chart values; they will be replaced by the sample dataset below.
- Chatbot copy ("Let's dive in!", "Unlock insights"). Plain, short, specific text; guide in `docs/design/COPY.md`.
- Everything centred, the same size, the same emphasis. One primary action and one primary region per screen.
- Animation on everything. Motion only for the moments in your motion table, 150–300 ms, reduced-motion safe.
- Spinners over blank pages; skeletons shaped like the content instead.

## 6. Sample data for every screen

One consistent, fake but realistic story, so screens can be compared and nothing reads as filler:

- **Harbour Mutual** (a fictional insurer) moves customer, policy and claim records from a legacy system to a
  new one. This extends the fake fixtures the mapping and quality tests already use
  (`LEG_CUSTOMER` → `LP_CUSTOMER`, etc.), with plausible names from several countries, real-looking but
  invalid policy numbers, and dated claims.
- **Discover** uses a public, licensed open-data topic (proposed: flood-risk areas and river-level stations
  from a government open-data portal under an open licence) so licence and robots.txt states are real.
- Numbers in charts come from these datasets, not from random generators.

## 7. Scope beyond the brief and what it adds

Your Steps 2–7 add tools the project does not have yet. Each is free and local:

| Adds | Why |
|---|---|
| Storybook (Next.js + Vite builder) | stories for every component state |
| Playwright tests + screenshot comparison | main flow and light/dark visual regression |
| axe (via `@axe-core/playwright` and `vitest-axe`) | accessibility checks in CI |
| Lighthouse CI | performance budgets |
| Motion (`motion`) | the few animated moments; CSS transitions elsewhere |
| Zustand | small local state (density, demo mode) if React state is not enough |
| Prettier + a pre-commit hook (`lefthook`) | formatting |
| IBM Plex fonts (`@fontsource`) | self-hosted type |

Limits to state now: CI has never run on GitHub (no remote yet), so "compared on every pull request" will be
set up but not proven until a remote exists. Figma is not connected, so tokens stay in code and layouts are
described in `docs/design/`.

## 8. Decisions (approved 2026-12-08: the recommended option in each case)

1. Approve the sidebar changes in section 4 (Review Center at top, numbered stages, Reports and Dashboard
   merged, Conversion as an action, Admin renamed Settings), or keep the current 16 tabs.
2. Fonts: IBM Plex Sans + Plex Mono (recommended) or Source Sans 3 + JetBrains Mono.
3. Keep the deep teal accent, or name another.
4. Sample story: Harbour Mutual + flood-risk open data, or another domain you would rather demo.

After approval the order is: tokens and design-system page plus Storybook (screenshots in both themes for
your approval), then the Quality tab as the reference screen, then the other tabs in plan order.
