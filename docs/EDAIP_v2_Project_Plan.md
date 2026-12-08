# Enterprise Data & AI Intelligence Platform (EDAIP) v2 — Project Plan and Architecture

> Saved 2026-12-08 from the team's plan document (version 1.0, draft) as provided by the user.
> Text below is the plan as written. Where a later user decision overrides it, see
> "Decisions made since this plan" at the end; those notes are ours, not part of the plan.

## 1. Document control

| Item | Detail |
|---|---|
| Project title | Enterprise Data & AI Intelligence Platform (EDAIP) v2 |
| Document type | Project plan and high-level architecture |
| Team | [Names and roll numbers] |
| College and department | [Name] |
| Guide | [Name] |
| Academic year | [Year] |
| Version | 1.0 (draft) |
| Date | [Date] |

## 2. Summary

EDAIP v2 helps a person get trusted, analysis-ready data starting from nothing more than a topic. The user
describes the topic in plain words. The platform finds open data about it, collects it, reads any scanned
documents, checks the quality, cleans it with the user's approval, combines it with the user's own data if
there is any, and stores it in the warehouse the user chooses. The user can then analyse the data, design a
dashboard with a preview, and ask a chatbot questions about the results.

Two rules shape every part of the design.

1. AI proposes, a person or a fixed rule approves. No AI feature changes data on its own. Each section of the
   platform has a human review gate.
2. Every number can be traced. Numbers in reports come from stored queries, not from the language model.

The data moves through three layers, called the medallion architecture: Bronze (raw), Silver (validated and
cleaned) and Gold (ready for analysis).

An early prototype already covers part of the middle of this flow: quality scoring, review, cleaning, mapping
and a small warehouse load on a sample file. Everything else in this document is planned work.

## 3. What version 2 adds

| Area | Original specification | Version 2 |
|---|---|---|
| Starting point | The user brings files or tables | The user can also describe a topic and the platform finds open data |
| Sources | Files, SQL, APIs | Adds web collection, Databricks and similar platforms |
| Output formats | Parquet and warehouse tables | Also CSV and XLSX files for direct use |
| Mapping | Always available | Runs when more than one source is present |
| Warehouse | One local PostgreSQL warehouse | One-click load into the user's chosen warehouse |
| Dashboards | Power BI planned as a later layer | Dashboard builder with a live preview inside our UI, then approval and publishing |
| Chatbot | Broad copilot | Answers only about the analysed data |
| Review | Central Review Center | A review gate in every section (Section 7) |

## 4. The user journey

| # | Stage | What happens | Layer | Human review gate |
|---|---|---|---|---|
| 1 | Topic request | The user describes a topic. A language model turns it into search terms, a source list and a schema sketch. | n/a | G1: approve or edit the source list and licences |
| 2 | Collection | Connectors fetch from approved sources. The user can add own data. | Bronze | G2: see what landed, drop unwanted items |
| 3 | OCR | Images and scanned PDFs are read. | Bronze | G3: correct low-confidence fields |
| 4 | Conversion | Raw content becomes CSV, XLSX and Parquet. | Silver (draft) | G4: confirm columns and types |
| 5 | Validation and cleaning | Profile, score, custom assessment report, custom cleaning. | Silver | G5: set preferences, approve each risky action |
| 6 | Mapping and ETL | For multiple sources: map columns, build and run a pipeline. | Silver to Gold | G6: approve mappings and the pipeline plan |
| 7 | Warehouse load | One-click load using the user's credentials. | Gold | G7: confirm target, tables, write mode and counts |
| 8 | Analysis | Statistics, trends and a grounded report. | Gold | G8: review the report before sharing |
| 9 | Dashboard | The user designs, previews and publishes. | Gold | G9: explicit approval before publishing |
| 10 | Chatbot | Questions about the analysed data. | Gold | G10: feedback goes to an admin review queue |

## 5. High-level architecture

![EDAIP v2 high-level architecture](EDAIP_v2_architecture.png)

The top row runs left to right from sources to the Silver layer. The second row runs right to left from
integration to outputs. Numbers in lane titles match the stages in Section 4. The red band shows the ten
review gates. The grey band shows the shared services that support every stage. The editable draw.io version
is `EDAIP_v2_architecture.drawio` (not in this repository).

If only one source is used, the Integrate step is skipped and Silver data goes straight to Gold.

## 6. Medallion architecture

| Layer | Contents | Rules |
|---|---|---|
| Bronze | Everything exactly as collected. Each item records source URL or system, collection time, content hash, licence note and collector version. Images and PDFs sit next to their OCR output. | Append-only. Never edited. |
| Silver | Converted, standardised and cleaned data, plus quality reports. | A new version for every cleaning run. Older versions are kept. Rollback means repointing to an earlier version. |
| Gold | Data mapped to the canonical schema and loaded into the star schema, plus marts (business summaries). | Rebuilt by the pipeline. Dashboards, reports and the chatbot read only from here. |

This separation means that every change can be traced to one stage. It also means the original data can
always be used to replay the process.

## 7. Human review framework

All gates use the same Review Center screen, the same data tables and the same audit log.

| Gate | What is reviewed | Auto-approved when | Always needs a person |
|---|---|---|---|
| G1 | Source list and licences | Never | Always |
| G2 | Landed data summary | Counts and checks within expected limits | Unexpected size, type or personal data detected |
| G3 | OCR fields | Confidence at or above the threshold (default 0.80) | Below the threshold |
| G4 | Detected schema and types | Exact match with an earlier approved schema | New or changed schema |
| G5 | Cleaning actions | Low-risk deterministic rules, such as trimming spaces | Deleting rows, changing values, merging records |
| G6 | Mappings and pipeline plan | Confidence at or above the threshold (default 0.90), 1-to-1 mappings | Below the threshold, or any one-to-many or many-to-one mapping |
| G7 | Warehouse load | Never | Always, after a connection test |
| G8 | Report | Optional for internal reading | When flagged for wider sharing |
| G9 | Dashboard publishing | Never | Always |
| G10 | Chatbot feedback | n/a | Admin reviews thumbs-down items |

**Audit log.** Each decision stores who, when, the proposed change, the final change and the reason. The table
accepts new rows but rejects updates and deletes. This protects the log against changes through the
application. It does not protect against someone with full control of the database server.

## 8. Stage design

### 8.1 Topic request and source planning (stage 1)

The user types a topic, for example "electric vehicle sales in India". A language model produces a structured
plan: search terms, candidate source types and a rough list of columns the user might want. It does not browse
by itself and does not run code.

A deterministic step then matches the plan against a list of known connectors and approved source types. The
user sees the proposed sources with their licence information and approves or edits them at G1.

### 8.2 Collection (stage 2)

"All open sources" has no limit, so version 2 defines it as a set of connectors:

- open data portals, such as government and World Bank sites
- Wikipedia and Wikidata
- public dataset hubs
- open APIs
- ordinary web pages, collected politely

The user can also connect their own data through Databricks, SQL databases or file upload. Connectors share
one interface: test connection, discover schema, extract. The web collector follows these rules:

- check robots.txt and respect it
- limit request rates and identify itself
- record the licence and terms of each source
- skip sources whose terms forbid collection
- flag personal data for review

### 8.3 OCR (stage 3)

Images and scanned PDFs found during collection are classified, cleaned (straightened, denoised) and read with
PaddleOCR. Tesseract is the lighter fallback. Each extracted field gets a confidence score. Fields below the
threshold go to a correction screen. The raw image stays in Bronze and the extracted text and fields are
stored beside it.

### 8.4 Conversion (stage 4)

Raw content is converted into tables and saved as CSV, XLSX and Parquet, together with a schema record. The
user confirms column names and types at G4.

The .xlsb format needs a note. Python can read .xlsb files but cannot write them. Writing needs Excel itself.
We plan CSV, XLSX and Parquet by default, with .xlsb as an optional item if the team has access to Excel.

### 8.5 Validation and cleaning (stage 5)

This is the DQ validator. It profiles the data, calculates a 0 to 100 score from several dimensions
(completeness, validity, uniqueness, consistency, integrity, timeliness, accuracy against references) and
produces an assessment report. The report is customised in two ways:

- the user chooses which dimensions matter and their weights
- the user can add rules, such as an allowed range or a required field

Cleaning is separate from assessment. The validator never changes data. Cleaning actions come from a fixed
catalogue (trim, standardise case, fix types, handle missing values, remove duplicates, treat outliers). Each
action has a risk level. The user sets preferences, such as "never delete rows", and approves the rest. Each
run creates a new Silver version.

An LLM may suggest a standardisation table, for example for free-text city names. It never edits rows. The
suggested table goes through the same deterministic cleaning and review path as any other proposal.

### 8.6 Mapping and ETL (stage 6)

This stage runs when the user's own data and web data, or several web sources, must be combined. The planned
approach:

1. Trigger only for multiple sources. One source goes straight to Gold.
2. Propose a canonical schema. Use the best-covered and highest-quality source for each field, show the
   reasoning, and let the user edit.
3. Score column pairs with several signals. Name similarity, datatype fit, value overlap and embedding
   similarity. A learned score is added later, when enough approved mappings exist.
4. Find overlapping entities. The same company or person may appear in several sources. Merges always need
   review.
5. Write the pipeline as a YAML configuration, not code. A fixed runner executes it. The LLM may only fill a
   constrained structure.
6. Dry run. Run on about 100 sample rows and show before and after.
7. Run and reconcile. Check row counts and column totals. Store the configuration version so the run can be
   replayed.

The first version uses a simple Python runner. Airflow or Prefect can replace it when the flow is stable.

### 8.7 Warehouse load (stage 7)

Targets for the first release: PostgreSQL and MySQL. Planned next: Snowflake, BigQuery and Databricks SQL.
The flow:

1. The user enters credentials.
2. The system tests the connection.
3. The system shows the target schema, tables, write mode (append or replace) and expected row counts.
4. The user approves at G7.
5. The load runs and a reconciliation report is shown.

Credentials are encrypted at rest, never written to logs or the audit trail, and shown only in masked form.
We recommend a least-privilege database account. Session-only credentials are the default unless the user
chooses to save them.

### 8.8 Analysis and grounded reports (stage 8)

A fixed statistics service runs SQL and pandas calculations: key figures, trends, period-on-period change and
outliers. Each result is saved as a fact with an identifier, its value and the query that produced it. The
language model receives only these facts and writes the narrative with a fact identifier next to every number.
A checker then reads the draft, finds every number and confirms it matches a stored fact. Unmatched numbers
cause the section to be regenerated or flagged. In the report, each number links to its query.

The checker proves that numbers match. It cannot prove that the surrounding explanation is sound, so a person
reviews the report at G8.

### 8.9 Dashboard with preview and publishing (stage 9)

The dashboard is where the plan has the most outside dependencies, so it is built in layers.

1. Dashboard builder in our UI. The user picks charts, fields and filters. The design is stored as a JSON
   dashboard spec.
2. Live preview. Our interface renders the spec from Gold data. The user can edit titles, charts, colours and
   filters and see the result immediately.
3. Approval (G9). A screen lists what will be published, where, and from which tables.
4. Publishing targets, in this order:
   - An export bundle with the Gold tables, the spec and setup notes for Power BI or Tableau.
   - A free self-hosted target such as Metabase or Superset.
   - Direct publishing to Power BI or Tableau. Both need the user's own account, app registration and
     licence. We will check current licence and API requirements before promising this [verify]. It is a
     stretch goal.

### 8.10 Chatbot (stage 10)

The chatbot answers only about the analysed data and the approved reports.

- Questions about numbers go through text-to-SQL. The SQL is parsed and rejected unless it is a SELECT on
  allow-listed Gold tables, with a row limit.
- Every answer shows the SQL used.
- Questions about reports, quality results or mappings use retrieval over stored documents, with sensitivity
  filters.
- Questions outside the analysed data get a polite refusal.
- A request to change data, such as "delete duplicates", becomes a proposal in the Review Center and is never
  executed directly.
- Quality is measured on a labelled set of at least 50 questions.

## 9. Technology stack

| Need | Choice | Note |
|---|---|---|
| Backend | Python, FastAPI, modular monolith | One deployable application with clear internal modules |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui | One tab per component |
| Charts | Plotly and Recharts | Preview and dashboards |
| App database and warehouse | PostgreSQL | Separate schemas |
| Object storage | MinIO | Bronze, Silver and Gold files |
| Queue and cache | Redis with Celery | Long jobs run in the background |
| Vector store | Qdrant | Retrieval and catalog search |
| LLM | Local models through Ollama | Free, private and predictable. Needs enough RAM or a GPU. |
| LLM fallback | A free hosted tier | Rate limits and terms can change [verify] |
| OCR | PaddleOCR, Tesseract fallback | Free and local |
| Embeddings | A small local sentence-transformer model | Free |
| Orchestration | Python runner first, then Airflow or Prefect | Keep early setup light |
| Transformation | Pandas now, dbt for Gold models later | |
| Experiment tracking | MLflow (later stage) | |
| Observability | Prometheus and Grafana | |
| Packaging | Docker Compose | |

**Storage and free tiers.** No free service offers unlimited storage. For local development, storage is
limited by the team's disk. Free cloud tiers are small and may pause or change [verify current limits before
choosing]. We recommend MinIO on local disk for the project, with a free cloud bucket as an optional extra.

## 10. Frontend tabs

| Tab | Purpose |
|---|---|
| Home | Progress through the stages, pending reviews, latest score |
| Discover | Topic request, proposed sources, licence summary |
| Ingestion | Collected items, sizes, failures, add own data |
| OCR | Document viewer and field correction |
| Conversion | Detected schema, file formats |
| Quality | Score, dimensions, failed rules, custom rule setup |
| Cleaning | Proposed actions, risk levels, versions, rollback |
| Mapping | Source and target columns, confidence, reasoning |
| Pipelines | Pipeline plan, dry run, run history |
| Warehouse | Connection setup, load preview, reconciliation |
| Reports | Grounded reports with query links |
| Dashboard | Builder, live preview, publish approval |
| Chat | Chatbot with SQL shown |
| Review Center | All pending gates in one queue |
| Audit Log | History of decisions |
| Admin | Users, thresholds, connectors |

The Review Center and Audit Log stay one click away from every page.

## 11. Security, legal and ethics

| Concern | Approach |
|---|---|
| Scraping terms and law | Source allow-list, robots.txt, licence capture, user approval at G1. Legal review needed before any public use [seek guidance]. |
| Personal data | Detection during profiling, masked by default, flagged for review. The project demonstration uses no real personal data. |
| Credentials | Encrypted, never logged, masked, least privilege |
| SQL injection | Parameterised queries in the application. SELECT-only validated SQL in the chatbot. |
| Prompt injection | Collected web content is treated as data. It is never placed in system instructions. Tool permissions are checked by the backend regardless of what the model asks. |
| File uploads | Type, size and content checks before processing |
| Access control | Four roles: Admin, Steward, Analyst, Viewer |
| Audit | Append-only decision log and access log for sensitive reads |

## 12. Key data records

| Record | Main fields |
|---|---|
| sources | source id, type, URL or connection, licence, approval status |
| ingestion_runs | run id, source id, started, finished, rows, checksum, status |
| ocr_documents, ocr_fields | document id, field name, value, confidence, review status |
| dataset_versions | version id, dataset id, parent version, actions applied, rows before and after |
| dq_reports | report id, dataset version, scores per dimension, rule results |
| mapping_proposals | source column, target column, signal scores, confidence, reasoning, status |
| review_items, audit_log | item id, category, payload, reviewer, action, before, after, reason, time |
| report_facts | fact id, metric, value, query, source table, computed at |
| dashboard_specs | spec id, version, JSON, approved by |

## 13. Roadmap

| Phase | Deliverable | Status (as written in the plan) |
|---|---|---|
| 0 | FastAPI, PostgreSQL, MinIO, Docker Compose, Next.js shell | To do |
| 1 | File and database ingestion into Bronze with source metadata | Prototype handles CSV only |
| 2 | Profiling, DQ scoring and assessment report | Prototype has a basic version |
| 3 | Review Center, audit log, cleaning with versions | Prototype has a basic version |
| 4 | Conversion to CSV, XLSX and Parquet | To do |
| 5 | Mapping engine and YAML pipeline runner | Prototype has name and type signals |
| 6 | Warehouse connectors, one-click load, reconciliation | Prototype has a row-count check |
| 7 | Web collection with 2 or 3 connectors, licence capture, OCR | To do |
| 8 | Grounded report, dashboard builder and preview | Prototype has a template report |
| 9 | Chatbot, then publishing targets | To do |

**Minimum demonstration.** Phases 0 to 6, one web connector, the dashboard preview and the chatbot over one
dataset. Direct Power BI or Tableau publishing is listed as future work unless it is verified and working.

## 14. Testing and success criteria

| Area | Check |
|---|---|
| Score calculation | Matches a hand calculation on a test file |
| Raw data | Bronze checksums are unchanged after every stage |
| Gates | Cleaning, load and publishing cannot run while a review is pending |
| Rejection | A rejected change is not applied and appears in the audit log |
| Audit log | Updates and deletes fail |
| Mapping | Accuracy on a labelled set of [number] columns reaches [target] |
| Reconciliation | Source, cleaned and loaded counts agree after approved removals |
| Grounding | The checker rejects a report with an unsupported number |
| Chatbot | Non-SELECT SQL is rejected. Out-of-scope questions are refused. Accuracy on 50 or more labelled questions is measured. |
| Web collector | robots.txt is respected and licences are recorded |
| Load | A test load into PostgreSQL and one more target gives matching counts |
| End to end | A scripted run from topic to dashboard preview passes |

## 15. Risks

| Risk | Likelihood | Impact | Response |
|---|---|---|---|
| Scope too large | High | High | Fix the minimum demonstration in Section 13 |
| Legal problems with scraping | Medium | High | Source allow-list, licence capture, user approval |
| Poor web data quality | High | Medium | The validator and review gates are designed for this |
| Free LLM too slow or weak | Medium | Medium | Constrained outputs, deterministic code for fixed procedures, smaller tasks |
| Dashboard publishing needs paid accounts | High | Medium | Own preview and export first |
| Credential leak | Low | High | Encryption, masking, no logging |
| Reviewers approve without reading | Medium | High | Show affected rows, require a reason for high-risk actions |
| Setup differs between laptops | Medium | Medium | Docker Compose |
| Dependence on one team member | Medium | Medium | Shared repository, reviews, written notes |

## 16. Decisions needed from the team

1. Which warehouses must work in the demonstration?
2. Does the team have a GPU, or will the LLM run on CPU with a smaller model?
3. Is publishing to Power BI or Tableau required, or is a preview with an export acceptable?
4. Which two or three topics will be used for the demonstration?
5. Will the project use a hosted free LLM tier at all, or only local models?

## 17. Glossary

| Term | Meaning |
|---|---|
| Audit log | A permanent history of decisions |
| Bronze, Silver, Gold | Raw, cleaned and analysis-ready data layers |
| Canonical schema | The standard set of columns that all sources are mapped to |
| Dashboard spec | A saved description of a dashboard in JSON |
| DQ | Data quality |
| ETL | Extract, Transform, Load |
| Gate | A point where a person must review before the process continues |
| Grounded report | A report whose numbers come from stored queries |
| LLM | Large language model |
| Mapping engine | The part that proposes how source columns match target columns |
| OCR | Optical character recognition, reading text from images |
| Reconciliation | Comparing counts and totals to confirm data moved correctly |
| Star schema | A fact table linked to dimension tables |

---

## Decisions made since this plan (repository notes, not part of the plan)

- **LLM (§9, §16 Q2 and Q5):** no local LLM (user decision 2026-12-08). The LLM is an optional hosted
  OpenAI-compatible API (`configs/llm.yaml`, Groq by default). Everything works with no key set. Ollama is not used.
- **Queue (§9):** the plan names Celery; the platform runs RQ + Redis (`docs/INTEGRATION_NOTES.md` §4).
  Open for confirmation in Phase 1 Step 0.
- **Roadmap numbering (§13):** the repository's phases follow `docs/INTEGRATION_NOTES.md` §6 and
  `docs/TASKS.md`, not the plan's numbering. Repository Phase 1 = plan stages 1–3 (topic, collection, OCR).
