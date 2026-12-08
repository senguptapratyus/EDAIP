"""Per-client storage (docs/DQ_IMAP_PLAN.md section 4): one database (local) or one Neon project
(neon) per client, one schema per phase created on first use, a catalog, and run_id lineage.
The control plane holds routing only; client data never goes there."""
