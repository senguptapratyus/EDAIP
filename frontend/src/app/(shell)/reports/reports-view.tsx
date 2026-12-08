"use client";

import { Check, Download, Eye, FileCheck2, LayoutDashboard, ScrollText } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ChartCard, HBarChart, MultiLineChart, SimpleTable, TrendLine } from "@/components/charts/charts";
import { SqlBlock } from "@/components/data/sql-block";
import { StageFrame } from "@/components/stage/stage-frame";
import { LayerChip } from "@/components/status/layer-chip";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatInt, formatShortDate } from "@/lib/format";
import { CHAT_SAMPLE, QUALITY_TREND } from "@/lib/sample/harbour-mutual";
import { useWorkspace } from "@/lib/workspace";

interface GroundedMetric {
  id: string;
  label: string;
  value: string;
  queryId: string;
  sql: string;
}

const REPORT_METRICS: GroundedMetric[] = [
  {
    id: "m1",
    label: "Active policies",
    value: "51,948",
    queryId: "q_active_policies_total",
    sql: "SELECT COUNT(*) AS active_policies FROM gold.policies WHERE status = 'active';",
  },
  {
    id: "m2",
    label: "Motor share of active policies",
    value: "24,118 (46.4%)",
    queryId: "q_active_by_product",
    sql: CHAT_SAMPLE.sql,
  },
  {
    id: "m3",
    label: "Customers reconciled",
    value: "48,212",
    queryId: "q_gold_customers_count",
    sql: "SELECT COUNT(*) AS customers FROM gold.customers;",
  },
  {
    id: "m4",
    label: "Flood-zone high-exposure policies",
    value: "3,418",
    queryId: "q_flood_exposure_count",
    sql: "SELECT COUNT(*) AS exposed FROM gold.policies p JOIN gold.flood_risk_areas f ON p.postcode_prefix = f.postcode_prefix WHERE f.flood_band = 'high';",
  },
];

const CLAIMS_VS_POLICIES = [
  { month: "Jul", policies: 58_120, claims: 10_410 },
  { month: "Aug", policies: 59_004, claims: 10_890 },
  { month: "Sep", policies: 59_840, claims: 11_120 },
  { month: "Oct", policies: 60_510, claims: 11_640 },
  { month: "Nov", policies: 61_280, claims: 12_010 },
  { month: "Dec", policies: 61_905, claims: 12_384 },
];

export function ReportsView() {
  const { proposeDemoReview } = useWorkspace();
  const [selectedMetric, setSelectedMetric] = useState<GroundedMetric>(REPORT_METRICS[1]);
  const [previewMode, setPreviewMode] = useState(false);
  const [showProductChart, setShowProductChart] = useState(true);
  const [showTrendChart, setShowTrendChart] = useState(true);
  const [showVolumeChart, setShowVolumeChart] = useState(true);

  const productData = CHAT_SAMPLE.rows.map((r) => ({
    label: r.product_code,
    value: r.active_policies,
  }));

  const exportMarkdown = () => {
    const md = [
      "# Harbour Mutual Gold Summary Report",
      "",
      "Every figure below is verified against stored Gold SQL queries.",
      "",
      ...REPORT_METRICS.map((m) => `- **${m.label}**: ${m.value} (\`${m.queryId}\`)`),
    ].join("\n");
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "harbour_mutual_gold_report.md";
    a.click();
    URL.revokeObjectURL(url);
    toast.success("Exported harbour_mutual_gold_report.md");
  };

  const proposeReportReview = () => {
    const id = proposeDemoReview({
      gate: "G8",
      title: "Review Harbour Mutual Gold report before wider sharing (4 verified queries)",
      dataset: "Gold release v1",
      rows: 61_905,
      risk: "low",
      reason: "4 / 4 report figures verified by grounding validator; 0 unsupported numbers.",
      proposer: "reports:validator",
    });
    toast.success(`Proposed ${id} for report review under gate G8`);
  };

  const proposePublish = () => {
    const id = proposeDemoReview({
      gate: "G9",
      title: "Publish Harbour Mutual dashboard (built on 4 verified queries)",
      dataset: "Gold release v1",
      rows: 61_905,
      risk: "low",
      reason: "4 / 4 report figures verified by grounding validator; 0 unsupported numbers.",
      proposer: "reports:validator",
    });
    toast.success(`Proposed ${id} for dashboard publication under gate G9`);
  };

  return (
    <StageFrame
      id="reports"
      actions={
        <>
          <Button variant="outline" onClick={exportMarkdown}>
            <Download aria-hidden /> Export bundle
          </Button>
          <Button variant="outline" onClick={proposeReportReview}>
            <Check aria-hidden /> Propose report review (G8)
          </Button>
          <Button onClick={proposePublish}>
            <Check aria-hidden /> Propose dashboard publication (G9)
          </Button>
        </>
      }
    >
      <Tabs defaultValue="report">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <TabsList aria-label="Reports and dashboards">
            <TabsTrigger value="report">
              <ScrollText aria-hidden className="size-4" /> Grounded report
            </TabsTrigger>
            <TabsTrigger value="dashboard">
              <LayoutDashboard aria-hidden className="size-4" /> Dashboard builder &amp; preview
            </TabsTrigger>
          </TabsList>
          <div className="flex items-center gap-2">
            <LayerChip layer="gold" version={1} />
            <StatusBadge tone="success" label="4 / 4 numbers verified" icon={FileCheck2} />
          </div>
        </div>

        <TabsContent value="report" className="pt-2">
          <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
            <article className="space-y-5 rounded-lg border border-border bg-surface p-6">
              <div className="border-b border-border pb-3">
                <p className="text-overline text-muted-foreground uppercase">Gold-only executive brief</p>
                <h2 className="mt-1 text-section">Harbour Mutual Portfolio &amp; Flood Exposure</h2>
                <p className="mt-1 text-small text-muted-foreground">
                  Click any cited figure to inspect the exact read-only Gold SQL query that produced it.
                </p>
              </div>

              <p className="text-body leading-relaxed">
                Across the reconciled Gold tables, Harbour Mutual holds{" "}
                <button
                  type="button"
                  onClick={() => setSelectedMetric(REPORT_METRICS[0])}
                  className="inline-flex items-center rounded-xs bg-brand-soft px-1.5 font-mono text-data font-medium text-brand hover:underline"
                >
                  {REPORT_METRICS[0].value}
                </button>{" "}
                active policies across{" "}
                <button
                  type="button"
                  onClick={() => setSelectedMetric(REPORT_METRICS[2])}
                  className="inline-flex items-center rounded-xs bg-brand-soft px-1.5 font-mono text-data font-medium text-brand hover:underline"
                >
                  {REPORT_METRICS[2].value}
                </button>{" "}
                customers. Motor remains the largest line at{" "}
                <button
                  type="button"
                  onClick={() => setSelectedMetric(REPORT_METRICS[1])}
                  className="inline-flex items-center rounded-xs bg-brand-soft px-1.5 font-mono text-data font-medium text-brand hover:underline"
                >
                  {REPORT_METRICS[1].value}
                </button>{" "}
                policies. Enriching Silver policies with Environment Agency open data identified{" "}
                <button
                  type="button"
                  onClick={() => setSelectedMetric(REPORT_METRICS[3])}
                  className="inline-flex items-center rounded-xs bg-brand-soft px-1.5 font-mono text-data font-medium text-brand hover:underline"
                >
                  {REPORT_METRICS[3].value}
                </button>{" "}
                policies in high-risk flood bands.
              </p>

              <ul className="divide-y divide-border border-t border-border">
                {REPORT_METRICS.map((m) => (
                  <li key={m.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedMetric(m)}
                      className="flex w-full items-center justify-between gap-4 py-2.5 text-left hover:bg-hover"
                    >
                      <span className="text-body">{m.label}</span>
                      <span className="flex items-center gap-3">
                        <span className="font-mono text-caption text-muted-foreground">{m.queryId}</span>
                        <span className="font-mono text-data font-medium tabular">{m.value}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </article>

            <aside className="space-y-4">
              <div className="rounded-lg border border-border bg-surface p-5">
                <p className="text-overline text-muted-foreground uppercase">Citation inspector</p>
                <h3 className="mt-1 text-subsection">{selectedMetric.label}</h3>
                <p className="mt-1 font-mono text-figure text-brand tabular">{selectedMetric.value}</p>
                <p className="mt-1 text-caption text-muted-foreground">
                  Stored query <code className="font-mono text-foreground">{selectedMetric.queryId}</code> · checked by validator
                </p>
              </div>
              <SqlBlock sql={selectedMetric.sql} title={selectedMetric.queryId} validated />
            </aside>
          </div>
        </TabsContent>

        <TabsContent value="dashboard" className="space-y-4 pt-2">
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-surface px-4 py-3">
            <div className="flex flex-wrap items-center gap-5">
              <div className="flex items-center gap-2">
                <Switch id="w-prod" checked={showProductChart} onCheckedChange={setShowProductChart} disabled={previewMode} />
                <Label htmlFor="w-prod">Active policies by product</Label>
              </div>
              <div className="flex items-center gap-2">
                <Switch id="w-qual" checked={showTrendChart} onCheckedChange={setShowTrendChart} disabled={previewMode} />
                <Label htmlFor="w-qual">Quality trend</Label>
              </div>
              <div className="flex items-center gap-2">
                <Switch id="w-vol" checked={showVolumeChart} onCheckedChange={setShowVolumeChart} disabled={previewMode} />
                <Label htmlFor="w-vol">Policies vs claims</Label>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Eye aria-hidden className="size-4 text-muted-foreground" />
              <Label htmlFor="preview-pub">Preview published layout</Label>
              <Switch id="preview-pub" checked={previewMode} onCheckedChange={setPreviewMode} />
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {showProductChart ? (
              <ChartCard
                title="Active policies by product"
                description="From gold.policies"
                unit="policies"
                updatedAt="2026-12-08T07:44:00Z"
                chart={<HBarChart data={productData} name="Active policies" />}
                table={
                  <SimpleTable
                    headers={["Product", "Active policies"]}
                    rows={CHAT_SAMPLE.rows.map((r) => [r.product_code, formatInt(r.active_policies)])}
                  />
                }
              />
            ) : null}

            {showTrendChart ? (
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
                table={
                  <SimpleTable
                    headers={["Run", "Score"]}
                    rows={QUALITY_TREND.map((r) => [r.run, r.score.toFixed(1)])}
                  />
                }
              />
            ) : null}

            {showVolumeChart ? (
              <ChartCard
                className="lg:col-span-2"
                title="Policies and claims volume"
                description="Monthly Gold snapshots"
                unit="records"
                updatedAt="2026-12-08T07:44:00Z"
                chart={
                  <MultiLineChart
                    data={CLAIMS_VS_POLICIES}
                    xKey="month"
                    series={[
                      { key: "policies", label: "Policies" },
                      { key: "claims", label: "Claims" },
                    ]}
                  />
                }
                table={
                  <SimpleTable
                    headers={["Month", "Policies", "Claims"]}
                    rows={CLAIMS_VS_POLICIES.map((r) => [r.month, formatInt(r.policies), formatInt(r.claims)])}
                  />
                }
              />
            ) : null}
          </div>
        </TabsContent>
      </Tabs>
    </StageFrame>
  );
}
