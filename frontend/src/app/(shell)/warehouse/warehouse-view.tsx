"use client";

import { Check, Database, Lock, PlugZap, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { SimpleTable } from "@/components/charts/charts";
import { ReasonField } from "@/components/review/decision-panel";
import { StageFrame } from "@/components/stage/stage-frame";
import { LayerChip } from "@/components/status/layer-chip";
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
import { formatInt } from "@/lib/format";
import { useWorkspace } from "@/lib/workspace";

interface GoldLoadPlan {
  id: string;
  table: string;
  sourceRows: number;
  targetTable: string;
  mode: "replace" | "append";
  lastVerified: string;
}

const LOAD_PLANS: GoldLoadPlan[] = [
  { id: "load-pol", table: "gold.policies", sourceRows: 61_905, targetTable: "analytics.public.policies", mode: "replace", lastVerified: "2026-12-08 07:55" },
  { id: "load-cust", table: "gold.customers", sourceRows: 48_212, targetTable: "analytics.public.customers", mode: "replace", lastVerified: "2026-12-08 07:55" },
  { id: "load-flood", table: "gold.flood_risk_areas", sourceRows: 3_418, targetTable: "analytics.public.flood_risk_areas", mode: "append", lastVerified: "2026-12-08 07:55" },
];

export function WarehouseView() {
  const { proposeDemoReview } = useWorkspace();
  const [connector, setConnector] = useState("analytics-pg");
  const [host, setHost] = useState("analytics-warehouse.internal:5432");
  const [mode, setMode] = useState<"replace" | "append">("replace");
  const [tested, setTested] = useState(true);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [reason, setReason] = useState("");

  const totalRows = LOAD_PLANS.reduce((acc, p) => acc + p.sourceRows, 0);

  const testConnection = () => {
    setTested(true);
    toast.success("Connection test passed", {
      description: `${connector === "analytics-pg" ? "PostgreSQL" : "MySQL"} at ${host} · 14 ms latency · write schema verified.`,
    });
  };

  const proposeLoad = () => {
    const id = proposeDemoReview({
      gate: "G7",
      title: `Load ${LOAD_PLANS.length} Gold tables (${formatInt(totalRows)} rows) into ${connector}`,
      dataset: "Gold release bundle",
      rows: totalRows,
      risk: "high",
      reason: reason.trim(),
      proposer: "user:a.okafor",
    });
    setConfirmOpen(false);
    setReason("");
    toast.success(`Proposed high-risk warehouse load ${id} (G7)`, {
      description: "Waiting in Review Center before anything is written to the warehouse.",
    });
  };

  return (
    <StageFrame
      id="warehouse"
      actions={
        <>
          <Button variant="outline" onClick={testConnection}>
            <PlugZap aria-hidden /> Test connection
          </Button>
          <Button onClick={() => setConfirmOpen(true)} disabled={!tested}>
            <Check aria-hidden /> Propose warehouse load (G7)
          </Button>
        </>
      }
    >
      <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr]">
        <section aria-labelledby="conn-heading" className="space-y-4 rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center justify-between border-b border-border pb-2">
            <h2 id="conn-heading" className="flex items-center gap-2 text-subsection">
              <Database aria-hidden className="size-4 text-muted-foreground" /> Target warehouse
            </h2>
            <StatusBadge tone={tested ? "success" : "warning"} label={tested ? "Verified" : "Untested"} />
          </div>

          <div className="space-y-3">
            <div className="space-y-1.5">
              <Label htmlFor="wh-conn">Connector</Label>
              <Select value={connector} onValueChange={(v) => { setConnector(v); setTested(false); }}>
                <SelectTrigger id="wh-conn">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="analytics-pg">PostgreSQL · analytics-prod</SelectItem>
                  <SelectItem value="reporting-mysql">MySQL · reporting-replica</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="wh-host">Host &amp; port</Label>
              <Input id="wh-host" value={host} onChange={(e) => { setHost(e.target.value); setTested(false); }} className="font-mono text-data" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="wh-mode">Load strategy</Label>
              <Select value={mode} onValueChange={(v) => setMode(v as "replace" | "append")}>
                <SelectTrigger id="wh-mode">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="replace">Replace target table (atomic swap)</SelectItem>
                  <SelectItem value="append">Append new records</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="rounded-md border border-border bg-surface-2 p-3 text-caption text-muted-foreground">
            <p className="flex items-center gap-1.5 font-medium text-foreground">
              <Lock aria-hidden className="size-3.5" /> Credentials encrypted at rest (Fernet)
            </p>
            <p className="mt-1">
              Secrets are never stored in plain text or written to logs or the audit trail. Only Gold tables can be loaded.
            </p>
          </div>
        </section>

        <section aria-labelledby="load-plan-heading" className="space-y-4 rounded-lg border border-border bg-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
            <div>
              <h2 id="load-plan-heading" className="text-subsection">
                Gold tables queued for load
              </h2>
              <p className="text-caption text-muted-foreground">
                Loaded row counts are reconciled immediately after commit.
              </p>
            </div>
            <LayerChip layer="gold" version={1} />
          </div>
          <SimpleTable
            headers={["Gold source", "Target table", "Rows", "Mode"]}
            rows={LOAD_PLANS.map((p) => [p.table, p.targetTable, formatInt(p.sourceRows), mode])}
          />
        </section>
      </div>

      <AlertDialog open={confirmOpen} onOpenChange={(o) => !o && setConfirmOpen(false)}>
        <AlertDialogContent className="sm:max-w-lg">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              Propose high-risk warehouse load?
            </AlertDialogTitle>
            <AlertDialogDescription>
              Loading {formatInt(totalRows)} Gold rows ({mode} mode) into {connector} requires gate G7 approval with a
              typed reason.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <ReasonField value={reason} onChange={setReason} required minChars={10} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <Button disabled={reason.trim().length < 10} onClick={proposeLoad}>
              <Check aria-hidden /> Propose load (G7)
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </StageFrame>
  );
}
