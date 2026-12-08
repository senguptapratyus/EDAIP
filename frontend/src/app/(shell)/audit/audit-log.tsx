"use client";

import { Activity, ShieldCheck, ShieldX } from "lucide-react";
import { useMemo, useState } from "react";

import { DataTable, type Density, DensityToggle, type TableColumn } from "@/components/data/data-table";
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Time } from "@/components/ui/time";
import type { AuditEvent } from "@/lib/api/client";
import { useAudit, useVerifyAudit } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";

const ACTIONS = ["review.proposed", "review.approved", "review.rejected", "review.auto_approved"];

const ACTION_TONE: Record<string, "success" | "danger" | "info" | "neutral"> = {
  "review.approved": "success",
  "review.rejected": "danger",
  "review.auto_approved": "info",
};

export function AuditLog() {
  const [action, setAction] = useState("all");
  const [density, setDensity] = useState<Density>("comfortable");
  const [open, setOpen] = useState<AuditEvent | null>(null);
  const audit = useAudit(action === "all" ? undefined : action);
  const verify = useVerifyAudit();

  const columns = useMemo<TableColumn<AuditEvent>[]>(
    () => [
      { accessorKey: "id", header: "#", meta: { numeric: true }, size: 70 },
      { accessorKey: "occurred_at", header: "When", cell: (c) => <Time value={c.getValue() as string} /> },
      { accessorKey: "actor", header: "Who" },
      {
        accessorKey: "action",
        header: "Action",
        cell: (c) => {
          const a = c.getValue() as string;
          return <StatusBadge tone={ACTION_TONE[a] ?? "neutral"} label={a} />;
        },
      },
      { accessorKey: "entity_type", header: "Entity" },
      {
        id: "summary",
        header: "Details",
        enableSorting: false,
        cell: (c) => {
          const d = c.row.original.details as Record<string, unknown>;
          const text = String(d.title ?? d.reason ?? d.gate ?? "");
          return <span className="block max-w-96 truncate text-muted-foreground">{text}</span>;
        },
      },
    ],
    [],
  );

  return (
    <>
      <PageHeader
        icon={Activity}
        title="Audit Log"
        description="Every proposal, decision and change, in order. The database refuses edits and deletions, and each entry is chained to the one before it, so tampering is detectable."
        actions={
          <Button variant="outline" onClick={() => verify.mutate()} disabled={verify.isPending}>
            <ShieldCheck aria-hidden /> {verify.isPending ? "Checking…" : "Verify integrity"}
          </Button>
        }
      />

      {verify.data ? (
        <div
          role="status"
          className={
            verify.data.ok
              ? "mb-6 flex items-start gap-3 rounded-lg border border-success/30 bg-success-soft p-4 text-body"
              : "mb-6 flex items-start gap-3 rounded-lg border border-danger/30 bg-danger-soft p-4 text-body"
          }
        >
          {verify.data.ok ? (
            <ShieldCheck aria-hidden className="mt-0.5 size-4 text-success" />
          ) : (
            <ShieldX aria-hidden className="mt-0.5 size-4 text-danger" />
          )}
          <p>
            {verify.data.ok
              ? `Intact: all ${formatInt(verify.data.checked)} entries match their hashes and link correctly.`
              : `Problem at entry #${verify.data.first_bad_id}: ${verify.data.problem}. ${formatInt(verify.data.checked)} entries before it are intact.`}
          </p>
        </div>
      ) : verify.isError ? (
        <ErrorState className="mb-6" title="Integrity check failed to run" error={verify.error} />
      ) : null}

      {audit.isError ? (
        <ErrorState title="Could not load the audit log" error={audit.error} onRetry={() => audit.refetch()} />
      ) : audit.isLoading ? (
        <ListSkeleton rows={6} />
      ) : audit.data && audit.data.total === 0 && action === "all" ? (
        <EmptyState icon={Activity} title="No activity yet" description="Decisions and changes will be recorded here as soon as they happen." />
      ) : (
        <DataTable
          columns={columns}
          data={audit.data?.items ?? []}
          density={density}
          height={560}
          caption="Audit events"
          onRowClick={setOpen}
          rowLabel={(e) => `Event ${e.id}: ${e.action} by ${e.actor}`}
          empty="No events match this filter."
          toolbar={
            <div className="flex flex-wrap items-center gap-3">
              <Select value={action} onValueChange={setAction}>
                <SelectTrigger className="w-56" aria-label="Filter by action">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All actions</SelectItem>
                  {ACTIONS.map((a) => (
                    <SelectItem key={a} value={a}>
                      {a}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <span className="tabular">{formatInt(audit.data?.total)} events</span>
              <DensityToggle value={density} onChange={setDensity} />
            </div>
          }
        />
      )}

      <Sheet open={open !== null} onOpenChange={(o) => !o && setOpen(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>Event #{open?.id}</SheetTitle>
            <SheetDescription>
              {open?.action} by {open?.actor} · <Time value={open?.occurred_at} />
            </SheetDescription>
          </SheetHeader>
          {open ? (
            <div className="space-y-4 px-4 pb-6 text-body">
              <div>
                <p className="mb-1 text-caption text-muted-foreground">Details (secrets are removed before storage)</p>
                <pre className="overflow-auto rounded-lg bg-surface-2 p-3 font-mono text-caption">{JSON.stringify(open.details, null, 2)}</pre>
              </div>
              <div className="space-y-1 font-mono text-caption break-all text-muted-foreground">
                <p><span className="font-sans text-foreground">Entity:</span> {open.entity_type} {open.entity_id}</p>
                <p><span className="font-sans text-foreground">Hash:</span> {open.hash}</p>
                <p><span className="font-sans text-foreground">Previous:</span> {open.prev_hash}</p>
              </div>
            </div>
          ) : null}
        </SheetContent>
      </Sheet>
    </>
  );
}
