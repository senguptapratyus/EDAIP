"use client";

import { Check, Download, History, RotateCcw, ShieldAlert, Sparkles, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { DiffViewer } from "@/components/data/diff-viewer";
import { ReasonField } from "@/components/review/decision-panel";
import { StageFrame } from "@/components/stage/stage-frame";
import { LayerChip, layerRule } from "@/components/status/layer-chip";
import { StatusBadge } from "@/components/status/status-badge";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Time } from "@/components/ui/time";
import { formatInt, formatNumber } from "@/lib/format";
import { useReviewerName } from "@/lib/reviewer";
import {
  CUSTOMER_COLUMNS,
  CUSTOMERS_AFTER,
  CUSTOMERS_BEFORE,
  type CustomerRow,
} from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

interface CleaningRuleItem {
  id: string;
  label: string;
  column: string;
  affectedRows: number;
  enabled: boolean;
}

const BUILTIN_RULES: CleaningRuleItem[] = [
  { id: "r1", label: "Trim leading and trailing spaces", column: "name, status", affectedRows: 1_410, enabled: true },
  { id: "r2", label: "Collapse double internal whitespace", column: "name", affectedRows: 312, enabled: true },
  { id: "r3", label: "Strip wrapping quotes around names", column: "name", affectedRows: 184, enabled: true },
  { id: "r4", label: "Normalise curly apostrophes to ASCII", column: "name", affectedRows: 97, enabled: true },
  { id: "r5", label: "Lowercase email addresses", column: "email", affectedRows: 2_184, enabled: true },
  { id: "r6", label: "Strip mailto: prefix from emails", column: "email", affectedRows: 146, enabled: true },
  { id: "r7", label: "Normalise phone spacing and hyphens", column: "phone", affectedRows: 1_907, enabled: true },
  { id: "r8", label: "Prepend country calling code where unambiguous", column: "phone", affectedRows: 1_120, enabled: true },
  { id: "r9", label: "Standardise dates to ISO YYYY-MM-DD", column: "signup_date", affectedRows: 611, enabled: true },
  { id: "r10", label: "Lowercase status enums", column: "status", affectedRows: 236, enabled: true },
  { id: "r11", label: "Convert null tokens (N/A, null, -) to empty", column: "all", affectedRows: 409, enabled: true },
  { id: "r12", label: "Preserve leading zeroes on postcodes", column: "postcode", affectedRows: 428, enabled: true },
  { id: "r13", label: "Normalise Unicode NFC accents", column: "name", affectedRows: 88, enabled: true },
  { id: "r14", label: "Flag malformed emails without blanking", column: "email", affectedRows: 319, enabled: true },
];

function downloadText(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function CleaningView() {
  const { activeDataset, versions, rollbackVersion, proposeDemoReview } = useWorkspace();
  const [reviewer] = useReviewerName();
  const [rules, setRules] = useState<CleaningRuleItem[]>(BUILTIN_RULES);
  const [dedupMethod, setDedupMethod] = useState("keep-first");
  const [customRule, setCustomRule] = useState("");
  const [dropConfirm, setDropConfirm] = useState(false);
  const [dropReason, setDropReason] = useState("");
  const [exportFormat, setExportFormat] = useState<"csv" | "xlsx" | "parquet">("csv");

  const toggleRule = (id: string) =>
    setRules((prev) => prev.map((r) => (r.id === id ? { ...r, enabled: !r.enabled } : r)));

  // Dynamically reflect enabled rules in the before/after DiffViewer!
  const previewAfter = useMemo<CustomerRow[]>(() => {
    const enabled = new Set(rules.filter((r) => r.enabled).map((r) => r.id));
    return CUSTOMERS_BEFORE.map((before, i) => {
      const target = CUSTOMERS_AFTER[i];
      return {
        customer_id: before.customer_id,
        name: enabled.has("r1") || enabled.has("r2") || enabled.has("r3") || enabled.has("r4") ? target.name : before.name,
        email: enabled.has("r5") || enabled.has("r6") ? target.email : before.email,
        phone: enabled.has("r7") || enabled.has("r8") ? target.phone : before.phone,
        signup_date: enabled.has("r9") ? target.signup_date : before.signup_date,
        status: enabled.has("r1") || enabled.has("r10") ? target.status : before.status,
        postcode: before.postcode,
      };
    });
  }, [rules]);

  const enabledCount = rules.filter((r) => r.enabled).length;
  const totalProposedCells = rules.filter((r) => r.enabled).reduce((acc, r) => acc + r.affectedRows, 0);

  const proposeCellChanges = () => {
    const id = proposeDemoReview({
      gate: "G5",
      title: `Apply ${enabledCount} cleaning rules to create ${activeDataset.name} v${activeDataset.version + 1}`,
      rows: totalProposedCells,
      risk: "low",
      reason: `${enabledCount} of 14 default rules enabled${customRule.trim() ? ` + custom rule "${customRule.trim()}"` : ""}.`,
      proposer: "rule:edaip_dq",
    });
    toast.success(`Proposed ${id} under gate G5`, {
      description: "No Silver version is written until approved in Review Center.",
    });
  };

  const proposeDropDuplicates = () => {
    const id = proposeDemoReview({
      gate: "G5",
      title: `Drop 52 duplicate customer rows (${dedupMethod})`,
      rows: 52,
      risk: "high",
      reason: dropReason.trim(),
      proposer: "rule:edaip_dq",
    });
    setDropConfirm(false);
    setDropReason("");
    toast.success(`Proposed high-risk drop ${id} under gate G5`, {
      description: "Affected rows and typed reason attached for Review Center.",
    });
  };

  const exportVersion = (versionNum: number) => {
    if (exportFormat === "csv") {
      const header = CUSTOMER_COLUMNS.join(",");
      const body = previewAfter
        .map((r) => CUSTOMER_COLUMNS.map((c) => `"${String(r[c]).replaceAll('"', '""')}"`).join(","))
        .join("\n");
      downloadText(`customers_silver_v${versionNum}.csv`, `${header}\n${body}\n`, "text/csv;charset=utf-8");
      toast.success(`Exported customers_silver_v${versionNum}.csv`, {
        description: "Sample cleaned Silver rows downloaded as CSV.",
      });
    } else {
      toast.info(`Prepared ${exportFormat.toUpperCase()} export for Silver v${versionNum}`, {
        description: `Column types preserved (postcodes kept as string). Binary ${exportFormat.toUpperCase()} export runs via backend Phase 4 worker.`,
      });
    }
  };

  return (
    <StageFrame
      id="cleaning"
      actions={
        <>
          <Button variant="danger" onClick={() => setDropConfirm(true)}>
            <Trash2 aria-hidden /> Drop 52 duplicates…
          </Button>
          <Button onClick={proposeCellChanges} disabled={enabledCount === 0}>
            <Check aria-hidden /> Propose Silver v{activeDataset.version + 1} (G5)
          </Button>
        </>
      }
    >
      <section aria-labelledby="diff-heading" className="rounded-lg border border-border bg-surface p-5">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 id="diff-heading" className="text-section">
              Proposed diff · Customers v{activeDataset.version} → v{activeDataset.version + 1}
            </h2>
            <p className="text-small text-muted-foreground">
              Whitespace changes are shown with middle dots (<code className="font-mono">·</code>). Unchanged cells stay quiet.
            </p>
          </div>
          <span className="font-mono text-caption text-muted-foreground tabular">
            {enabledCount} / 14 rules active · {formatInt(totalProposedCells)} cell changes
          </span>
        </div>
        <DiffViewer
          before={CUSTOMERS_BEFORE}
          after={previewAfter}
          columns={CUSTOMER_COLUMNS}
          keyColumn="customer_id"
          caption="Sample customer rows"
        />
      </section>

      <Tabs defaultValue="rules">
        <TabsList aria-label="Cleaning options">
          <TabsTrigger value="rules">
            14 built-in rules <span className="ml-1 font-mono text-caption text-muted-foreground tabular">{enabledCount}</span>
          </TabsTrigger>
          <TabsTrigger value="versions">
            Silver versions &amp; export <span className="ml-1 font-mono text-caption text-muted-foreground tabular">{versions.length}</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="rules" className="space-y-4 pt-2">
          <div className="grid gap-4 rounded-lg border border-border bg-surface p-4 md:grid-cols-[16rem_1fr]">
            <div className="space-y-1.5">
              <Label htmlFor="dedup-method">Duplicate handling</Label>
              <Select value={dedupMethod} onValueChange={setDedupMethod}>
                <SelectTrigger id="dedup-method">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="keep-first">Keep first occurrence</SelectItem>
                  <SelectItem value="keep-last">Keep last occurrence</SelectItem>
                  <SelectItem value="keep-none">Drop all duplicates</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="custom-clean-rule">Additional rule in plain English (optional)</Label>
              <Input
                id="custom-clean-rule"
                value={customRule}
                onChange={(e) => setCustomRule(e.target.value)}
                placeholder="e.g. Standardise UK postcodes to uppercase with one space"
              />
            </div>
          </div>

          <ul className="grid gap-x-6 divide-y divide-border rounded-lg border border-border bg-surface px-4 md:grid-cols-2">
            {rules.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <Label htmlFor={`clean-${r.id}`} className="cursor-pointer font-medium">
                    {r.label}
                  </Label>
                  <p className="text-caption text-muted-foreground">
                    Column <span className="font-mono text-foreground">{r.column}</span> · {formatInt(r.affectedRows)} rows
                  </p>
                </div>
                <Switch id={`clean-${r.id}`} checked={r.enabled} onCheckedChange={() => toggleRule(r.id)} />
              </li>
            ))}
          </ul>
        </TabsContent>

        <TabsContent value="versions" className="space-y-4 pt-2">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3">
            <div className="flex items-center gap-2 text-small text-muted-foreground">
              <History aria-hidden className="size-4" />
              <span>Every cleaning run creates an immutable Silver version. Rollback points current without deleting history.</span>
            </div>
            <div className="flex items-center gap-2">
              <Select value={exportFormat} onValueChange={(v) => setExportFormat(v as "csv" | "xlsx" | "parquet")}>
                <SelectTrigger size="sm" className="w-28" aria-label="Export format">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="csv">CSV</SelectItem>
                  <SelectItem value="xlsx">Excel (.xlsx)</SelectItem>
                  <SelectItem value="parquet">Parquet</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <ul className="divide-y divide-border rounded-lg border border-border bg-surface">
            {versions
              .slice()
              .reverse()
              .map((v) => (
                <li
                  key={v.version}
                  className={cn("flex flex-wrap items-center justify-between gap-4 px-4 py-3", layerRule("silver"))}
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <LayerChip layer="silver" version={v.version} />
                      {v.current ? <StatusBadge tone="success" label="Current" /> : null}
                      <span className="font-mono text-caption text-muted-foreground tabular">
                        {formatInt(v.rows)} rows · quality {formatNumber(v.score, 1)}
                      </span>
                    </div>
                    <p className="text-body">{v.note}</p>
                    <p className="text-caption text-muted-foreground">
                      {v.author} · <Time value={v.createdAt} />
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button variant="outline" size="sm" onClick={() => exportVersion(v.version)}>
                      <Download aria-hidden /> Export {exportFormat.toUpperCase()}
                    </Button>
                    {!v.current ? (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          rollbackVersion(v.version, reviewer || "Priya Raman");
                          toast.success(`Rolled back current Silver version to v${v.version}`);
                        }}
                      >
                        <RotateCcw aria-hidden /> Restore
                      </Button>
                    ) : null}
                  </div>
                </li>
              ))}
          </ul>
        </TabsContent>
      </Tabs>

      <AlertDialog open={dropConfirm} onOpenChange={(o) => !o && setDropConfirm(false)}>
        <AlertDialogContent className="sm:max-w-lg">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              Propose dropping 52 duplicate rows?
            </AlertDialogTitle>
            <AlertDialogDescription>
              Removing rows is high-risk under gate G5. Give a reason (at least 10 characters); the proposal will still
              wait in Review Center before anything is deleted.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <ReasonField value={dropReason} onChange={setDropReason} required minChars={10} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <Button
              variant="danger"
              disabled={dropReason.trim().length < 10}
              onClick={proposeDropDuplicates}
            >
              <Sparkles aria-hidden /> Propose drop for G5 review
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </StageFrame>
  );
}
