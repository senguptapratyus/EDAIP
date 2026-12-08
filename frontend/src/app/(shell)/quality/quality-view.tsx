"use client";

import { ArrowRight, BookOpenCheck, Check, Play, Plus, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { ChartCard, SimpleTable, TrendLine } from "@/components/charts/charts";
import { DimensionBars } from "@/components/charts/dimension-bars";
import { ScoreGauge } from "@/components/charts/score-gauge";
import { Sparkline } from "@/components/charts/sparkline";
import { DataTable, type TableColumn } from "@/components/data/data-table";
import { StageFrame } from "@/components/stage/stage-frame";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatInt, formatNumber, formatShortDate } from "@/lib/format";
import {
  CUSTOMERS_BEFORE,
  FAILED_RULES,
  type FailedRule,
  QUALITY_DIMENSIONS,
  QUALITY_OVERALL,
  QUALITY_PREVIOUS,
  QUALITY_TREND,
} from "@/lib/sample/harbour-mutual";
import { useWorkspace } from "@/lib/workspace";

const SEVERITY = {
  high: { tone: "danger", label: "High" },
  medium: { tone: "warning", label: "Medium" },
  low: { tone: "neutral", label: "Low" },
} as const;

interface CustomRule {
  id: string;
  column: string;
  plainEnglish: string;
  dimension: (typeof QUALITY_DIMENSIONS)[number]["id"];
  matchedRows: number;
}

const INITIAL_CUSTOM_RULES: CustomRule[] = [
  {
    id: "cr-1",
    column: "email",
    plainEnglish: "Email address must not start with mailto: and must contain a domain dot",
    dimension: "validity",
    matchedRows: 2_184,
  },
  {
    id: "cr-2",
    column: "postcode",
    plainEnglish: "Postcode must preserve leading zeroes and match 5-digit or Irish Eircode format",
    dimension: "validity",
    matchedRows: 428,
  },
];

const SAMPLE_FAILING_VALUES: Record<string, { customer_id: string; value: string; note: string }[]> = {
  email: [
    { customer_id: "1003", value: "mailto:carla@example.net", note: "Contains mailto: prefix" },
    { customer_id: "1004", value: "dan@example", note: "Missing top-level domain" },
  ],
  phone: [
    { customer_id: "1002", value: "(020) 7946-0002", note: "Missing country calling code (+44)" },
    { customer_id: "1003", value: "020 7946 0003", note: "Local trunk prefix 0 instead of +44" },
    { customer_id: "1006", value: "01 555 0106", note: "Missing +353 country code" },
  ],
  signup_date: [
    { customer_id: "1002", value: "15/01/2024", note: "DD/MM/YYYY instead of ISO YYYY-MM-DD" },
    { customer_id: "1004", value: "03.02.2024", note: "Dotted European format; ambiguous month/day" },
  ],
  postcode: [
    { customer_id: "1005", value: "4567", note: "Leading zero dropped in earlier export" },
  ],
  status: [
    { customer_id: "1002", value: "Active", note: "Mixed title case" },
    { customer_id: "1003", value: "ACTIVE ", note: "Trailing space and upper case" },
    { customer_id: "1006", value: "Closed", note: "Title case instead of lowercase 'closed'" },
  ],
  customer_id: [
    { customer_id: "1002", value: "1002", note: "Duplicate record at row 214 (matches row 12)" },
    { customer_id: "1187", value: "1187", note: "Duplicate record at row 3,907" },
  ],
  updated_at: [
    { customer_id: "1001", value: "2024-01-15", note: "Older than 24 months SLA" },
  ],
};

export function QualityView() {
  const { activeDataset, density, setDensity, proposeDemoReview } = useWorkspace();
  const [target, setTarget] = useState(85);
  const [mode, setMode] = useState<"quick" | "deep">("deep");
  const [preserveLeadingZeros, setPreserveLeadingZeros] = useState(true);
  const [selectedRule, setSelectedRule] = useState<FailedRule | null>(null);
  const [customRules, setCustomRules] = useState<CustomRule[]>(INITIAL_CUSTOM_RULES);
  const [newCol, setNewCol] = useState("phone");
  const [newRuleText, setNewRuleText] = useState("");
  const [runCounter, setRunCounter] = useState(0);

  const columns = useMemo<TableColumn<FailedRule>[]>(
    () => [
      {
        accessorKey: "rule",
        header: "Rule",
        cell: (c) => <span className="font-medium text-foreground">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "column",
        header: "Column",
        cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "dimension",
        header: "Dimension",
        cell: (c) => <span className="capitalize text-muted-foreground">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "severity",
        header: "Severity",
        cell: (c) => {
          const s = SEVERITY[c.getValue() as FailedRule["severity"]];
          return <StatusBadge tone={s.tone} label={s.label} />;
        },
      },
      {
        accessorKey: "failedRows",
        header: "Failed rows",
        meta: { numeric: true },
        cell: (c) => formatInt(c.getValue() as number),
      },
      {
        id: "trend",
        header: "Last 8 runs",
        enableSorting: false,
        cell: (c) => (
          <Sparkline
            values={c.row.original.history}
            label={`${c.row.original.rule}: failed rows, last 8 runs`}
          />
        ),
      },
    ],
    [],
  );

  const overallScore = activeDataset.qualityScore ?? QUALITY_OVERALL;
  const totalFailed = FAILED_RULES.reduce((acc, r) => acc + r.failedRows, 0);

  const runAssessment = () => {
    setRunCounter((c) => c + 1);
    toast.success("Read-only assessment finished", {
      description: `${activeDataset.name} (${mode} mode): ${formatNumber(overallScore, 1)} / 100 across 6 dimensions. Zero data changed.`,
    });
  };

  const proposeSignOff = () => {
    const id = proposeDemoReview({
      gate: "G4",
      title: `Sign off quality assessment for ${activeDataset.name} v${activeDataset.version} (${formatNumber(overallScore, 1)} / 100)`,
      rows: totalFailed,
      risk: "low",
      reason: `7 rules flagged across ${formatInt(activeDataset.rows || 48_212)} rows; target threshold ${target}.`,
      proposer: "rule:edaip_dq",
    });
    toast.success(`Proposed ${id} under gate G4`, {
      description: "Waiting in Review Center for steward sign-off.",
    });
  };

  const addCustomRule = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRuleText.trim()) return;
    const rule: CustomRule = {
      id: `cr-${customRules.length + 1}`,
      column: newCol,
      plainEnglish: newRuleText.trim(),
      dimension: "validity",
      matchedRows: CUSTOMERS_BEFORE.filter((row) => {
        const val = String(row[newCol as keyof typeof row] ?? "");
        return val.includes("(") || val.includes("/") || val.includes("mailto:") || val.trim() !== val;
      }).length,
    };
    setCustomRules((prev) => [rule, ...prev]);
    setNewRuleText("");
    toast.success("Plain-English rule checked", {
      description: `Tested on sample rows for column '${rule.column}' (${rule.matchedRows} failing sample rows).`,
    });
  };

  const sampleFailures = selectedRule ? (SAMPLE_FAILING_VALUES[selectedRule.column] ?? []) : [];

  return (
    <StageFrame
      id="quality"
      actions={
        <>
          <Button variant="outline" onClick={proposeSignOff}>
            <Check aria-hidden /> Sign off findings (G4)
          </Button>
          <Button onClick={runAssessment}>
            <Play aria-hidden /> Run assessment
          </Button>
        </>
      }
    >
      <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
        <section
          aria-labelledby="score-heading"
          className="rounded-lg border border-border bg-surface p-5"
        >
          <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2 border-b border-border pb-3">
            <div>
              <h2 id="score-heading" className="text-section">
                Quality profile · {activeDataset.name}
              </h2>
              <p className="text-small text-muted-foreground">
                Read-only assessment across six dimensions · {formatInt(activeDataset.rows || 48_212)} rows inspected
              </p>
            </div>
            <div className="flex items-center gap-2 text-caption text-muted-foreground">
              <Label htmlFor="quality-target" className="text-caption">
                Target
              </Label>
              <Select value={String(target)} onValueChange={(v) => setTarget(Number(v))}>
                <SelectTrigger id="quality-target" size="sm" className="w-20">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="80">80</SelectItem>
                  <SelectItem value="85">85</SelectItem>
                  <SelectItem value="90">90</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div key={runCounter} className="grid items-center gap-6 sm:grid-cols-[auto_1fr]">
            <ScoreGauge value={overallScore} previous={QUALITY_PREVIOUS} />
            <DimensionBars dimensions={QUALITY_DIMENSIONS} target={target} />
          </div>
        </section>

        <ChartCard
          title="Overall quality, last 8 runs"
          description="Weighted mean across six dimensions"
          unit="score out of 100"
          updatedAt={activeDataset.updatedAt}
          chart={
            <TrendLine
              data={QUALITY_TREND}
              xKey="run"
              yKey="score"
              name="Quality score"
              domain={[60, 100]}
              target={{ value: target, label: `Target ${target}` }}
              formatX={formatShortDate}
              height={220}
            />
          }
          table={
            <SimpleTable
              headers={["Run date", "Score"]}
              rows={QUALITY_TREND.map((r) => [r.run, r.score.toFixed(1)])}
            />
          }
        />
      </div>

      <Tabs defaultValue="findings">
        <TabsList aria-label="Quality workspace sections">
          <TabsTrigger value="findings">
            Failed rules <span className="ml-1 font-mono text-caption text-muted-foreground tabular">{FAILED_RULES.length}</span>
          </TabsTrigger>
          <TabsTrigger value="custom">
            Plain-English rules <span className="ml-1 font-mono text-caption text-muted-foreground tabular">{customRules.length}</span>
          </TabsTrigger>
          <TabsTrigger value="settings">Assessment settings</TabsTrigger>
        </TabsList>

        <TabsContent value="findings" className="pt-2">
          <DataTable
            columns={columns}
            data={FAILED_RULES}
            density={density}
            onRowClick={setSelectedRule}
            rowLabel={(r) => `Inspect rule ${r.rule} on column ${r.column}`}
            height={360}
            caption="Failed quality rules"
            toolbar={
              <div className="flex flex-wrap items-center gap-3">
                <span className="inline-flex items-center gap-1.5 text-small text-muted-foreground">
                  <BookOpenCheck aria-hidden className="size-4" />
                  Click any rule to inspect failing rows and propose a fix
                </span>
              </div>
            }
          />
        </TabsContent>

        <TabsContent value="custom" className="space-y-4 pt-2">
          <form
            onSubmit={addCustomRule}
            className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-end"
          >
            <div className="space-y-1.5 sm:w-44">
              <Label htmlFor="rule-col">Column</Label>
              <Select value={newCol} onValueChange={setNewCol}>
                <SelectTrigger id="rule-col">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="email">email</SelectItem>
                  <SelectItem value="phone">phone</SelectItem>
                  <SelectItem value="signup_date">signup_date</SelectItem>
                  <SelectItem value="status">status</SelectItem>
                  <SelectItem value="postcode">postcode</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="rule-text">Rule in plain English</Label>
              <Input
                id="rule-text"
                value={newRuleText}
                onChange={(e) => setNewRuleText(e.target.value)}
                placeholder="e.g. Phone numbers must include an international + prefix"
              />
            </div>
            <Button type="submit" variant="outline" disabled={!newRuleText.trim()}>
              <Plus aria-hidden /> Test rule
            </Button>
          </form>

          <ul className="divide-y divide-border rounded-lg border border-border bg-surface">
            {customRules.map((cr) => (
              <li key={cr.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                <div className="min-w-0">
                  <p className="text-body font-medium">{cr.plainEnglish}</p>
                  <p className="mt-0.5 text-caption text-muted-foreground">
                    Column <span className="font-mono text-foreground">{cr.column}</span> · dimension{" "}
                    <span className="capitalize">{cr.dimension}</span>
                  </p>
                </div>
                <span className="font-mono text-data text-muted-foreground tabular">
                  {formatInt(cr.matchedRows)} flagged
                </span>
              </li>
            ))}
          </ul>
        </TabsContent>

        <TabsContent value="settings" className="pt-2">
          <div className="grid gap-6 rounded-lg border border-border bg-surface p-5 md:grid-cols-2">
            <div className="space-y-4">
              <h3 className="flex items-center gap-2 text-subsection">
                <SlidersHorizontal aria-hidden className="size-4 text-muted-foreground" /> Profiling configuration
              </h3>
              <div className="space-y-1.5">
                <Label htmlFor="assess-mode">Assessment depth</Label>
                <Select value={mode} onValueChange={(v) => setMode(v as "quick" | "deep")}>
                  <SelectTrigger id="assess-mode" className="w-60">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="quick">Quick (column types &amp; nulls)</SelectItem>
                    <SelectItem value="deep">Deep (all 6 dimensions + custom rules)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex items-center justify-between gap-4 border-t border-border pt-4">
                <div>
                  <Label htmlFor="keep-zeros">Read all columns as text first</Label>
                  <p className="text-caption text-muted-foreground">
                    Prevents pandas/CSV parsers from stripping leading zeroes from postcodes and IDs.
                  </p>
                </div>
                <Switch
                  id="keep-zeros"
                  checked={preserveLeadingZeros}
                  onCheckedChange={setPreserveLeadingZeros}
                />
              </div>
            </div>
            <div className="space-y-2 rounded-md border border-border bg-surface-2 p-4 text-small">
              <p className="font-medium text-foreground">Safety guarantee</p>
              <p className="text-muted-foreground">
                Quality assessment is strictly read-only (`edaip_dq.assess`). Findings are logged under gate{" "}
                <span className="font-mono text-foreground">G4</span>; fixes can only be proposed in Cleaning (
                <span className="font-mono text-foreground">G5</span>) and approved before a new Silver version is created.
              </p>
              <div className="pt-2">
                <Button variant="outline" size="sm" onClick={() => setDensity(density === "compact" ? "comfortable" : "compact")}>
                  Table density: {density}
                </Button>
              </div>
            </div>
          </div>
        </TabsContent>
      </Tabs>

      <Drawer open={selectedRule !== null} onOpenChange={(o) => !o && setSelectedRule(null)}>
        <DrawerContent size="md">
          <DrawerHeader>
            <DrawerTitle>{selectedRule?.rule}</DrawerTitle>
            <DrawerDescription>
              <span className="capitalize">{selectedRule?.dimension}</span> · column{" "}
              <span className="font-mono">{selectedRule?.column}</span> · {activeDataset.name} v{activeDataset.version}
            </DrawerDescription>
          </DrawerHeader>
          {selectedRule ? (
            <DrawerBody className="space-y-5">
              <dl className="grid grid-cols-[8rem_1fr] gap-y-2 text-small">
                <dt className="text-muted-foreground">Failed rows</dt>
                <dd className="font-mono tabular">
                  {formatInt(selectedRule.failedRows)} of {formatInt(activeDataset.rows || 48_212)} (
                  {formatNumber((selectedRule.failedRows / (activeDataset.rows || 48_212)) * 100, 1)}%)
                </dd>
                <dt className="text-muted-foreground">Severity</dt>
                <dd>
                  <StatusBadge
                    tone={SEVERITY[selectedRule.severity].tone}
                    label={SEVERITY[selectedRule.severity].label}
                  />
                </dd>
                <dt className="text-muted-foreground">8-run trend</dt>
                <dd>
                  <Sparkline
                    values={selectedRule.history}
                    label={`${selectedRule.rule} trend`}
                  />
                </dd>
              </dl>

              <div className="space-y-2">
                <h3 className="text-small font-semibold">Sample failing values</h3>
                {sampleFailures.length ? (
                  <ul className="divide-y divide-border rounded-md border border-border bg-surface-2">
                    {sampleFailures.map((f) => (
                      <li key={`${f.customer_id}-${f.value}`} className="px-3 py-2 text-small">
                        <div className="flex items-center justify-between gap-2">
                          <code className="font-mono text-data text-foreground">{f.value}</code>
                          <span className="font-mono text-caption text-muted-foreground">id {f.customer_id}</span>
                        </div>
                        <p className="mt-0.5 text-caption text-muted-foreground">{f.note}</p>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-small text-muted-foreground">No sample rows captured for this rule.</p>
                )}
              </div>
            </DrawerBody>
          ) : null}
          <DrawerFooter>
            <Button
              variant="outline"
              onClick={() => {
                if (!selectedRule) return;
                const id = proposeDemoReview({
                  gate: "G4",
                  title: `Investigate quality finding: ${selectedRule.rule} (${selectedRule.column})`,
                  rows: selectedRule.failedRows,
                  risk: selectedRule.severity === "high" ? "high" : "low",
                  reason: `${formatInt(selectedRule.failedRows)} rows failed ${selectedRule.dimension} rule on '${selectedRule.column}'.`,
                  proposer: "rule:edaip_dq",
                });
                toast.success(`Sent ${id} to Review Center (G4)`);
                setSelectedRule(null);
              }}
            >
              Send to G4 review
            </Button>
            <Button asChild>
              <Link href="/cleaning">
                Propose fix in Cleaning <ArrowRight aria-hidden />
              </Link>
            </Button>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </StageFrame>
  );
}
