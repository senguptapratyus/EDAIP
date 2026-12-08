"use client";

import { Check, Play, RefreshCw, Workflow } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { SimpleTable } from "@/components/charts/charts";
import { StageFrame } from "@/components/stage/stage-frame";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { formatInt } from "@/lib/format";
import { useWorkspace } from "@/lib/workspace";

const PIPELINE_YAML = `name: harbour_silver_to_gold
version: 3
inputs:
  - name: customers
    ref: silver.customers@v3
  - name: policies
    ref: silver.policies@v2
  - name: flood_zones
    ref: gold.flood_risk_areas@v1
steps:
  - join: policies LEFT JOIN customers ON customer_id
  - enrich: policies LEFT JOIN flood_zones ON postcode_prefix
  - aggregate: gold.policy_exposure_by_product
reconciliation:
  assert_row_count: policies == gold.policies
  allow_silent_drops: false`;

interface ReconciliationRow {
  step: string;
  inputRows: number;
  outputRows: number;
  delta: number;
  status: "ok" | "checked";
}

const RECONCILIATION: ReconciliationRow[] = [
  { step: "1. Read Silver Customers v3", inputRows: 48_212, outputRows: 48_212, delta: 0, status: "ok" },
  { step: "2. Read Silver Policies v2", inputRows: 61_905, outputRows: 61_905, delta: 0, status: "ok" },
  { step: "3. Left-join Customers onto Policies", inputRows: 61_905, outputRows: 61_905, delta: 0, status: "ok" },
  { step: "4. Enrich with Flood Risk Areas", inputRows: 61_905, outputRows: 61_905, delta: 0, status: "checked" },
];

export function PipelinesView() {
  const { proposeDemoReview } = useWorkspace();
  const [dryRunRan, setDryRunRan] = useState(true);
  const [lastRunStatus, setLastRunStatus] = useState<"ready" | "failed">("ready");

  const runDryRun = () => {
    setDryRunRan(true);
    setLastRunStatus("ready");
    toast.success("Dry run passed", {
      description: "61,905 input policy rows reconciled against 61,905 Gold output rows (0 silent drops).",
    });
  };

  const proposeRun = () => {
    const id = proposeDemoReview({
      gate: "G6",
      title: "Run pipeline harbour_silver_to_gold (61,905 Gold rows)",
      dataset: "Policies v2 + Customers v3 + Flood risk",
      rows: 61_905,
      risk: "low",
      reason: "Dry run reconciled 61,905 → 61,905 rows with 0 drops.",
      proposer: "pipeline:harbour_silver_to_gold",
    });
    toast.success(`Proposed ${id} under gate G6`, {
      description: "Pipeline run waits in Review Center before writing Gold tables.",
    });
  };

  return (
    <StageFrame
      id="pipelines"
      actions={
        <>
          <Button variant="outline" onClick={runDryRun}>
            <Play aria-hidden /> Run dry run
          </Button>
          <Button onClick={proposeRun} disabled={!dryRunRan}>
            <Check aria-hidden /> Propose pipeline run (G6)
          </Button>
        </>
      }
    >
      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <section aria-labelledby="yaml-heading" className="rounded-lg border border-border bg-surface p-5">
          <div className="mb-3 flex items-center justify-between border-b border-border pb-2">
            <h2 id="yaml-heading" className="flex items-center gap-2 text-subsection">
              <Workflow aria-hidden className="size-4 text-muted-foreground" /> Pipeline definition (YAML)
            </h2>
            <span className="font-mono text-caption text-muted-foreground">harbour_silver_to_gold.yaml</span>
          </div>
          <pre className="overflow-x-auto rounded-md border border-border bg-surface-2 p-3 font-mono text-data leading-relaxed">
            <code>{PIPELINE_YAML}</code>
          </pre>
        </section>

        <section aria-labelledby="recon-heading" className="space-y-4 rounded-lg border border-border bg-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
            <div>
              <h2 id="recon-heading" className="text-subsection">
                Dry run &amp; row-count reconciliation
              </h2>
              <p className="text-caption text-muted-foreground">
                Every pipeline requires a dry run before real Gold execution.
              </p>
            </div>
            {lastRunStatus === "ready" ? (
              <StatusBadge tone="success" label="0 silent drops" />
            ) : (
              <Button size="sm" variant="outline" onClick={runDryRun}>
                <RefreshCw aria-hidden /> Retry dry run
              </Button>
            )}
          </div>
          <SimpleTable
            headers={["Step", "Input rows", "Output rows", "Delta"]}
            rows={RECONCILIATION.map((r) => [
              r.step,
              formatInt(r.inputRows),
              formatInt(r.outputRows),
              String(r.delta),
            ])}
          />
        </section>
      </div>
    </StageFrame>
  );
}
