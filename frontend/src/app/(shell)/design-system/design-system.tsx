"use client";

import { Boxes, Check, Database, Inbox, Plus, ShieldAlert, X } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { ChartCard, HBarChart, MultiLineChart, SimpleTable } from "@/components/charts/charts";
import { DataTable, type Density, DensityToggle, type TableColumn } from "@/components/data/data-table";
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { ReasonField } from "@/components/review/decision-panel";
import { AffectedRowsTable } from "@/components/review/affected-rows";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { GateBadge, ReviewStatusBadge, RiskBadge, StatusBadge } from "@/components/status/status-badge";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

/* ---------------------------------------------------------------- fake data (deterministic) */

function rng(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}

type FakeRow = { id: number; city: string; category: string; amount: number; score: number; status: string };
const CITIES = ["Lisbon", "Oslo", "Nairobi", "Lima", "Hanoi", "Perth", "Quito", "Riga"];
const CATEGORIES = ["Housing", "Transport", "Health", "Education", "Energy"];
const STATUSES = ["valid", "valid", "valid", "warning", "invalid"];

function makeRows(n: number): FakeRow[] {
  const r = rng(42);
  return Array.from({ length: n }, (_, i) => ({
    id: i + 1,
    city: CITIES[Math.floor(r() * CITIES.length)],
    category: CATEGORIES[Math.floor(r() * CATEGORIES.length)],
    amount: Math.round(r() * 90000) / 100,
    score: Math.round(r() * 100) / 100,
    status: STATUSES[Math.floor(r() * STATUSES.length)],
  }));
}

const ISSUES = [
  { label: "Missing values", value: 412 },
  { label: "Bad dates", value: 268 },
  { label: "Duplicates", value: 131 },
  { label: "Out of range", value: 87 },
  { label: "Bad format", value: 44 },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"];
const TREND = MONTHS.map((m, i) => ({
  month: m,
  ingested: 1200 + i * 180 + (i % 3) * 90,
  validated: 1000 + i * 170 + (i % 2) * 60,
  rejected: 140 - i * 9 + (i % 3) * 12,
}));

const AFFECTED = [
  { row: 18, column: "date_of_report", before: "03/04/2024", after: "2024-04-03" },
  { row: 77, column: "date_of_report", before: "4 Mar 2024", after: "2024-03-04" },
  { row: 203, column: "date_of_report", before: "2024.03.05", after: "2024-03-05" },
];

/* ---------------------------------------------------------------- building blocks */

function Section({ id, title, description, children }: { id: string; title: string; description?: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="scroll-mt-20 space-y-4">
      <div>
        <h2 id={id} className="text-lg font-semibold tracking-tight">
          {title}
        </h2>
        {description ? <p className="mt-0.5 max-w-3xl text-sm text-muted-foreground">{description}</p> : null}
      </div>
      {children}
    </section>
  );
}

function Panel({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-border bg-surface p-6 shadow-soft ${className}`}>{children}</div>;
}

function Swatch({ name, token, note }: { name: string; token: string; note?: string }) {
  return (
    <div className="flex items-center gap-3">
      <span aria-hidden className="size-10 shrink-0 rounded-lg border border-border" style={{ background: `var(${token})` }} />
      <div className="min-w-0">
        <p className="text-sm font-medium">{name}</p>
        <p className="truncate font-mono text-xs text-muted-foreground">{token}</p>
        {note ? <p className="text-xs text-muted-foreground">{note}</p> : null}
      </div>
    </div>
  );
}

const TOKENS = {
  Surfaces: [
    ["Background", "--background", "Page"],
    ["Surface", "--surface", "Cards, tables"],
    ["Surface 2", "--surface-2", "Subtle fills"],
    ["Border", "--border", "Dividers"],
    ["Input border", "--input", "≥3:1 against surface"],
  ],
  Text: [
    ["Foreground", "--foreground", "Body text, AA+"],
    ["Muted", "--muted-foreground", "Secondary text, AA"],
    ["Primary", "--primary", "The one accent"],
    ["Primary soft", "--primary-soft", "Accent tint"],
  ],
  Status: [
    ["Success", "--success", "Always with icon + label"],
    ["Warning", "--warning", "Always with icon + label"],
    ["Danger", "--danger", "Always with icon + label"],
    ["Info", "--info", "Always with icon + label"],
  ],
  Charts: [
    ["Series 1", "--chart-1", "Fixed order"],
    ["Series 2", "--chart-2", "Never cycled"],
    ["Series 3", "--chart-3", "CVD-validated"],
    ["Series 4", "--chart-4", ""],
    ["Series 5", "--chart-5", ""],
  ],
} as const;

const NAV = [
  ["colour", "Colour"],
  ["type", "Typography"],
  ["shape", "Spacing & shape"],
  ["controls", "Buttons & inputs"],
  ["status", "Status"],
  ["tables", "Tables"],
  ["charts", "Charts"],
  ["states", "Empty, loading, error"],
  ["review", "Review actions"],
] as const;

/* ---------------------------------------------------------------- review demo */

function ReviewDemo() {
  const [confirm, setConfirm] = useState<"approve" | "reject" | null>(null);
  const [reason, setReason] = useState("");
  const minChars = 10;
  const done = (what: string) => {
    setConfirm(null);
    setReason("");
    toast.success(what, { description: "Demo only: nothing was saved." });
  };

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Panel className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <GateBadge gate="G6" name="Mapping approval" />
          <ReviewStatusBadge status="pending" />
          <RiskBadge risk="low" />
        </div>
        <div>
          <p className="font-medium">Map “dob” → “date_of_birth”</p>
          <p className="mt-0.5 text-sm text-muted-foreground">Proposed by the mapping engine. Below the auto-approve threshold, so a person decides.</p>
        </div>
        <ConfidenceMeter value={0.83} threshold={0.9} />
        <div className="flex gap-2">
          <Button onClick={() => done("Approved")}>
            <Check aria-hidden /> Approve
          </Button>
          <Button variant="outline" className="text-danger hover:bg-danger-soft hover:text-danger" onClick={() => done("Rejected")}>
            <X aria-hidden /> Reject
          </Button>
        </div>
      </Panel>

      <Panel className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <GateBadge gate="G5" name="Cleaning approval" />
          <ReviewStatusBadge status="pending" />
          <RiskBadge risk="high" />
        </div>
        <div>
          <p className="font-medium">Standardise 3 report dates to ISO 8601</p>
          <p className="mt-0.5 text-sm text-muted-foreground">High-risk: you see the affected rows and must give a reason before it goes ahead.</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => setConfirm("approve")}>
            <Check aria-hidden /> Approve…
          </Button>
          <Button variant="outline" className="text-danger hover:bg-danger-soft hover:text-danger" onClick={() => setConfirm("reject")}>
            <X aria-hidden /> Reject…
          </Button>
        </div>
      </Panel>

      <AlertDialog open={confirm !== null} onOpenChange={(o) => !o && setConfirm(null)}>
        <AlertDialogContent className="sm:max-w-2xl">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              {confirm === "approve" ? "Approve high-risk action?" : "Reject high-risk action?"}
            </AlertDialogTitle>
            <AlertDialogDescription>Standardise 3 report dates to ISO 8601. 3 row(s) affected.</AlertDialogDescription>
          </AlertDialogHeader>
          <AffectedRowsTable rows={AFFECTED} total={3} height={160} />
          <ReasonField value={reason} onChange={setReason} required minChars={minChars} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Go back</AlertDialogCancel>
            <Button
              disabled={reason.trim().length < minChars}
              variant={confirm === "reject" ? "outline" : "default"}
              className={confirm === "reject" ? "text-danger hover:bg-danger-soft hover:text-danger" : undefined}
              onClick={() => done(confirm === "approve" ? "Approved" : "Rejected")}
            >
              {confirm === "approve" ? "Approve with reason" : "Reject with reason"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

/* ---------------------------------------------------------------- page */

export function DesignSystem() {
  const rows = useMemo(() => makeRows(1000), []);
  const [density, setDensity] = useState<Density>("comfortable");
  const [switchOn, setSwitchOn] = useState(true);

  const columns = useMemo<TableColumn<FakeRow>[]>(
    () => [
      { accessorKey: "id", header: "Row", meta: { numeric: true } },
      { accessorKey: "city", header: "City" },
      { accessorKey: "category", header: "Category" },
      {
        accessorKey: "amount",
        header: "Amount",
        meta: { numeric: true },
        cell: (c) => (c.getValue() as number).toLocaleString("en", { minimumFractionDigits: 2 }),
      },
      { accessorKey: "score", header: "Score", meta: { numeric: true }, cell: (c) => (c.getValue() as number).toFixed(2) },
      {
        accessorKey: "status",
        header: "Check",
        cell: (c) => {
          const v = c.getValue() as string;
          return v === "valid" ? (
            <StatusBadge tone="success" label="Valid" />
          ) : v === "warning" ? (
            <StatusBadge tone="warning" label="Warning" />
          ) : (
            <StatusBadge tone="danger" label="Invalid" />
          );
        },
      },
    ],
    [],
  );

  return (
    <div>
      <PageHeader
        icon={Boxes}
        title="Design system"
        description="The calm, readable building blocks every EDAIP screen uses. Switch light and dark with the theme button in the top bar to check both."
      />

      <nav aria-label="On this page" className="mb-10 flex flex-wrap gap-2">
        {NAV.map(([id, label]) => (
          <a
            key={id}
            href={`#${id}`}
            className="rounded-full border border-border bg-surface px-3 py-1 text-sm text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
          >
            {label}
          </a>
        ))}
      </nav>

      <div className="space-y-14">
        <Section id="colour" title="Colour" description="Warm off-white and deep slate in light mode; dark blue-grey and soft off-white in dark mode. One muted teal accent. Status colours are muted and never the only signal.">
          <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-4">
            {Object.entries(TOKENS).map(([group, list]) => (
              <Panel key={group} className="space-y-4">
                <h3 className="text-sm font-semibold">{group}</h3>
                {list.map(([name, token, note]) => (
                  <Swatch key={token} name={name} token={token} note={note || undefined} />
                ))}
              </Panel>
            ))}
          </div>
        </Section>

        <Section id="type" title="Typography" description="Inter for everything. Numbers use tabular figures so columns line up.">
          <Panel className="space-y-5">
            <p className="text-2xl font-semibold tracking-tight">Page title · 24 / semibold</p>
            <p className="text-lg font-semibold tracking-tight">Section title · 18 / semibold</p>
            <p className="text-base font-semibold">Card title · 16 / semibold</p>
            <p className="text-sm">Body text · 14 / regular. Clear sentences, short paragraphs, plain words.</p>
            <p className="text-sm text-muted-foreground">Secondary text · 14 / muted. Explains, never shouts.</p>
            <p className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Overline · 12 / caps</p>
            <div className="grid max-w-md grid-cols-2 gap-x-8 text-sm">
              <span className="text-muted-foreground">Proportional</span>
              <span className="text-muted-foreground">Tabular</span>
              <span>1,111.11<br />9,999.99</span>
              <span className="tabular">1,111.11<br />9,999.99</span>
            </div>
          </Panel>
        </Section>

        <Section id="shape" title="Spacing & shape" description="An 8 px grid, 12 px corners on cards, thin borders and soft shadows.">
          <Panel className="flex flex-wrap items-end gap-6">
            {[1, 2, 3, 4, 6, 8].map((n) => (
              <div key={n} className="text-center">
                <div className="mx-auto bg-primary-soft" style={{ width: n * 8, height: n * 8, borderRadius: 4 }} />
                <p className="mt-2 text-xs text-muted-foreground tabular">{n * 8}px</p>
              </div>
            ))}
            <div className="ml-auto flex gap-4">
              <div className="size-20 rounded-xl border border-border bg-surface shadow-soft" title="Soft shadow" />
              <div className="size-20 rounded-xl border border-border bg-surface shadow-raised" title="Raised shadow" />
            </div>
          </Panel>
        </Section>

        <Section id="controls" title="Buttons & inputs" description="Every control has a visible label and a clear focus ring. Try Tab.">
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <Button>Primary</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="outline">Outline</Button>
                <Button variant="ghost">Ghost</Button>
                <Button variant="link">Link</Button>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button size="sm">
                  <Plus aria-hidden /> Small
                </Button>
                <Button size="lg">Large</Button>
                <Button size="icon" aria-label="Add">
                  <Plus aria-hidden />
                </Button>
                <Button disabled>Disabled</Button>
              </div>
            </Panel>
            <Panel className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="ds-name">Dataset name</Label>
                <Input id="ds-name" placeholder="e.g. Air quality 2024" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="ds-layer">Layer</Label>
                <Select defaultValue="silver">
                  <SelectTrigger id="ds-layer" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="bronze">Bronze (raw)</SelectItem>
                    <SelectItem value="silver">Silver (cleaned)</SelectItem>
                    <SelectItem value="gold">Gold (analysis)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="ds-notes">Notes</Label>
                <Textarea id="ds-notes" rows={2} placeholder="Anything reviewers should know" />
              </div>
              <div className="flex items-center gap-3 sm:col-span-2">
                <Switch id="ds-switch" checked={switchOn} onCheckedChange={setSwitchOn} />
                <Label htmlFor="ds-switch">Flag personal data automatically</Label>
              </div>
            </Panel>
          </div>
        </Section>

        <Section id="status" title="Status" description="Status always pairs an icon with words, so it reads the same without colour.">
          <Panel className="space-y-5">
            <div className="flex flex-wrap gap-2">
              <StatusBadge tone="success" label="Passed" />
              <StatusBadge tone="warning" label="Needs a look" />
              <StatusBadge tone="danger" label="Failed" />
              <StatusBadge tone="info" label="Information" />
              <StatusBadge tone="neutral" label="Not started" />
              <StatusBadge tone="accent" label="In progress" />
            </div>
            <div className="flex flex-wrap gap-2">
              {["pending", "auto_approved", "approved", "rejected", "superseded"].map((s) => (
                <ReviewStatusBadge key={s} status={s} />
              ))}
              <RiskBadge risk="low" />
              <RiskBadge risk="high" />
              <GateBadge gate="G3" name="OCR approval" />
            </div>
            <div className="flex flex-wrap gap-8">
              <ConfidenceMeter value={0.97} threshold={0.9} />
              <ConfidenceMeter value={0.83} threshold={0.9} />
              <ConfidenceMeter value={0.62} threshold={0.8} />
            </div>
          </Panel>
        </Section>

        <Section id="tables" title="Tables" description="1,000 fake rows, virtualised so only visible rows render. Click a header to sort; choose the row density you prefer.">
          <DataTable
            columns={columns}
            data={rows}
            density={density}
            height={420}
            caption="Example rows (fake data)"
            toolbar={
              <div className="flex w-full items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground tabular">{rows.length.toLocaleString("en")} rows</p>
                <DensityToggle value={density} onChange={setDensity} />
              </div>
            }
          />
        </Section>

        <Section id="charts" title="Charts" description="Thin marks, quiet grids, direct labels, a tooltip on hover and a table view for every chart. Example data.">
          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard
              title="Quality issues found"
              description="Rows affected, by issue type"
              note="Example data."
              chart={<HBarChart data={ISSUES} name="Rows" />}
              table={<SimpleTable headers={["Issue", "Rows"]} rows={ISSUES.map((d) => [d.label, d.value])} />}
            />
            <ChartCard
              title="Rows per month"
              description="Ingested, validated and rejected"
              note="Example data."
              chart={
                <MultiLineChart
                  data={TREND}
                  xKey="month"
                  series={[
                    { key: "ingested", label: "Ingested" },
                    { key: "validated", label: "Validated" },
                    { key: "rejected", label: "Rejected" },
                  ]}
                />
              }
              table={<SimpleTable headers={["Month", "Ingested", "Validated", "Rejected"]} rows={TREND.map((d) => [d.month, d.ingested, d.validated, d.rejected])} />}
            />
          </div>
        </Section>

        <Section id="states" title="Empty, loading, error" description="Every screen says what is happening and what to do next.">
          <div className="grid gap-6 lg:grid-cols-3">
            <EmptyState
              icon={Inbox}
              title="No datasets yet"
              description="Upload a file or connect a database to get started."
              action={
                <Button size="sm">
                  <Database aria-hidden /> Add data
                </Button>
              }
            />
            <ListSkeleton rows={3} />
            <ErrorState
              className="self-start"
              title="Could not reach the database"
              error="Connection timed out after 3 seconds."
              onRetry={() => toast("Retrying… (demo)")}
            />
          </div>
        </Section>

        <Section id="review" title="Review actions" description="Approve and reject are always visible and calm. High-risk actions show the affected rows and need a typed reason.">
          <ReviewDemo />
        </Section>
      </div>
    </div>
  );
}
