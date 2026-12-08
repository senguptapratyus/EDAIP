"use client";

import { Inbox } from "lucide-react";

import { ChartCard, SimpleTable, TrendLine } from "@/components/charts/charts";
import { Sparkline } from "@/components/charts/sparkline";
import { DataTable, type TableColumn } from "@/components/data/data-table";
import { DiffViewer } from "@/components/data/diff-viewer";
import { SqlBlock } from "@/components/data/sql-block";
import {
  ChartSkeleton,
  EmptyState,
  ErrorState,
  ListSkeleton,
  NoPermissionState,
  OfflineState,
  TableSkeleton,
} from "@/components/feedback/states";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { formatInt, formatShortDate } from "@/lib/format";
import {
  CHAT_SAMPLE,
  CUSTOMER_COLUMNS,
  CUSTOMERS_AFTER,
  CUSTOMERS_BEFORE,
  FAILED_RULES,
  type FailedRule,
  MAPPING_THRESHOLD,
  MAPPINGS,
  type MappingRow,
  QUALITY_TREND,
} from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";

import { Panel, Section } from "./parts";

const SEVERITY = {
  high: { tone: "danger", label: "High" },
  medium: { tone: "warning", label: "Medium" },
  low: { tone: "neutral", label: "Low" },
} as const;

const RULE_COLUMNS: TableColumn<FailedRule>[] = [
  { accessorKey: "rule", header: "Rule", cell: (c) => <span className="font-medium">{c.getValue() as string}</span> },
  { accessorKey: "column", header: "Column", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  {
    accessorKey: "severity",
    header: "Severity",
    cell: (c) => {
      const s = SEVERITY[c.getValue() as FailedRule["severity"]];
      return <StatusBadge tone={s.tone} label={s.label} />;
    },
  },
  { accessorKey: "failedRows", header: "Failed rows", meta: { numeric: true }, cell: (c) => formatInt(c.getValue() as number) },
  {
    id: "trend",
    header: "Last 8 runs",
    enableSorting: false,
    cell: (c) => <Sparkline values={c.row.original.history} label={`${c.row.original.rule}: failed rows, last 8 runs`} />,
  },
];

const MAPPING_COLUMNS: TableColumn<MappingRow>[] = [
  { accessorKey: "source", header: "Source column", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  { accessorKey: "target", header: "Proposed target", cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span> },
  {
    accessorKey: "confidence",
    header: "Confidence",
    cell: (c) => {
      const v = c.getValue() as number;
      return (
        <span className={cn("inline-flex items-center gap-2", v < 0.5 && "text-muted-foreground")}>
          <ConfidenceMeter value={v} threshold={MAPPING_THRESHOLD} />
          {v < 0.5 ? <span className="text-caption">Low · check</span> : null}
        </span>
      );
    },
  },
];

export function DataSection() {
  return (
    <Section
      id="data"
      index="09"
      title="Data display"
      description="Quality as a gauge, bars, a failed-rules table with sparklines and a trend. Every chart has a table view, a unit and the time of the last refresh."
    >
      <div className="grid gap-6 2xl:grid-cols-[1fr_1.3fr]">
        <ChartCard
          title="Overall quality, last 8 runs"
          unit="score out of 100"
          updatedAt="2026-12-08T07:42:00Z"
          chart={
            <TrendLine
              data={QUALITY_TREND}
              xKey="run"
              yKey="score"
              name="Quality score"
              domain={[60, 100]}
              target={{ value: 85, label: "Target 85" }}
              formatX={formatShortDate}
            />
          }
          table={<SimpleTable headers={["Run", "Score"]} rows={QUALITY_TREND.map((r) => [r.run, r.score.toFixed(1)])} />}
        />
        <DataTable
          caption="Failed rules on Customers v3"
          columns={RULE_COLUMNS}
          data={FAILED_RULES}
          height={340}
          toolbar={<span>7 rules failed · Customers Silver v3</span>}
        />
      </div>

      <Panel>
        <h3 className="mb-3 text-subsection">Before and after cleaning</h3>
        <DiffViewer
          before={CUSTOMERS_BEFORE}
          after={CUSTOMERS_AFTER}
          columns={CUSTOMER_COLUMNS}
          keyColumn="customer_id"
          caption="Customers v3 → v4"
        />
      </Panel>

      <div className="grid gap-6 2xl:grid-cols-[1.6fr_1fr]">
        <DataTable
          caption="Column mappings, legacy to new system"
          columns={MAPPING_COLUMNS}
          data={MAPPINGS}
          height={340}
          toolbar={<span>Auto-approve at 0.90 · none reach it, so all go to review</span>}
        />
        <div className="space-y-3">
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-caption text-muted-foreground">You asked</p>
            <p className="font-medium">{CHAT_SAMPLE.question}</p>
            <p className="mt-3">{CHAT_SAMPLE.answer}</p>
          </div>
          <SqlBlock sql={CHAT_SAMPLE.sql} collapsible defaultOpen={false} title="SQL" />
          <SqlBlock sql={"-- Stored query q_active_by_product (used by report R-12)\n" + CHAT_SAMPLE.sql} validated={false} />
        </div>
      </div>
    </Section>
  );
}

export function StatesSection() {
  return (
    <Section
      id="states"
      index="10"
      title="States"
      description="Every screen designs loading, empty, partial, error, no permission and offline. Skeletons take the shape of what will arrive."
    >
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          <p className="text-overline text-muted-foreground uppercase">Empty</p>
          <EmptyState
            icon={Inbox}
            title="No findings yet"
            description="Run an assessment on Customers v3 to see which rules fail and on how many rows. Nothing in the data changes."
            action={<Button>Run assessment</Button>}
          />
          <p className="pt-2 text-overline text-muted-foreground uppercase">Error</p>
          <ErrorState
            title="The assessment did not finish"
            error="Column 'signup_date' could not be read as a date in 611 rows."
            hint="Open the column settings and choose the date format, then run it again."
            onRetry={() => undefined}
          />
          <p className="pt-2 text-overline text-muted-foreground uppercase">No permission</p>
          <NoPermissionState what="warehouse credentials" owner="Adaeze Okafor" />
          <p className="pt-2 text-overline text-muted-foreground uppercase">Offline</p>
          <OfflineState onRetry={() => undefined} />
        </div>
        <div className="space-y-3">
          <p className="text-overline text-muted-foreground uppercase">Loading</p>
          <TableSkeleton rows={4} columns={5} />
          <Panel>
            <ChartSkeleton height={140} />
          </Panel>
          <ListSkeleton rows={2} />
        </div>
      </div>
    </Section>
  );
}
