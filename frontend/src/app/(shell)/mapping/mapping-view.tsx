"use client";

import { Check, GitMerge } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { DataTable, type TableColumn } from "@/components/data/data-table";
import { StageFrame } from "@/components/stage/stage-frame";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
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
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { formatInt, formatScore } from "@/lib/format";
import { MAPPING_THRESHOLD, MAPPINGS, type MappingRow } from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

const ALTERNATES: Record<string, { target: string; confidence: number }[]> = {
  "LEG_CLAIM.POL_NO": [
    { target: "LP_POLICY.policy_number", confidence: 0.402 },
    { target: "LP_CLAIM.policy_number", confidence: 0.388 },
    { target: "LP_CLAIM.claim_id", confidence: 0.215 },
  ],
  "LEG_CLAIM.CLM_TXT": [
    { target: "LP_CLAIM.claim_status", confidence: 0.224 },
    { target: "LP_CLAIM.loss_description", confidence: 0.209 },
    { target: "LP_CLAIM.notes", confidence: 0.172 },
  ],
};

export function MappingView() {
  const { density, proposeDemoReview } = useWorkspace();
  const [rows, setRows] = useState<MappingRow[]>(MAPPINGS);
  const [selected, setSelected] = useState<MappingRow | null>(null);
  const [overrideTarget, setOverrideTarget] = useState<string>("");

  const autoCount = rows.filter((r) => r.confidence >= MAPPING_THRESHOLD).length;
  const reviewCount = rows.length - autoCount;

  const columns = useMemo<TableColumn<MappingRow>[]>(
    () => [
      {
        accessorKey: "source",
        header: "Source column",
        cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span>,
      },
      {
        accessorKey: "target",
        header: "Proposed target",
        cell: (c) => <span className="font-mono text-data">{c.getValue() as string}</span>,
      },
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
      {
        accessorKey: "ml",
        header: "ML",
        meta: { numeric: true },
        cell: (c) => formatScore(c.getValue() as number | null),
      },
      {
        accessorKey: "name",
        header: "Name",
        meta: { numeric: true },
        cell: (c) => formatScore(c.getValue() as number),
      },
      {
        id: "gate",
        header: "Routing",
        cell: (c) =>
          c.row.original.confidence >= MAPPING_THRESHOLD ? (
            <StatusBadge tone="info" label="Auto-approved" />
          ) : (
            <StatusBadge tone="warning" label="Needs G6" />
          ),
      },
    ],
    [],
  );

  const openRow = (row: MappingRow) => {
    setSelected(row);
    setOverrideTarget(row.target);
  };

  const proposeSingle = () => {
    if (!selected) return;
    const chosenTarget = overrideTarget || selected.target;
    setRows((prev) =>
      prev.map((r) => (r.source === selected.source ? { ...r, target: chosenTarget } : r)),
    );
    const id = proposeDemoReview({
      gate: "G6",
      title: `Map ${selected.source} → ${chosenTarget}`,
      dataset: selected.source.split(".")[0],
      rows: 12_384,
      confidence: selected.confidence,
      risk: "low",
      reason: `ML ${selected.ml?.toFixed(2) ?? "—"}, name similarity ${selected.name.toFixed(2)}; below ${MAPPING_THRESHOLD.toFixed(2)} threshold.`,
      proposer: "model:edaip_mapping",
    });
    setSelected(null);
    toast.success(`Proposed ${id} under gate G6`, {
      description: `${selected.source} → ${chosenTarget}`,
    });
  };

  const proposeAllPending = () => {
    const id = proposeDemoReview({
      gate: "G6",
      title: `Review ${reviewCount} column mappings below ${MAPPING_THRESHOLD.toFixed(2)}`,
      dataset: "LEG_* → LP_*",
      rows: 122_501,
      confidence: rows[0]?.confidence ?? 0.843,
      risk: "low",
      reason: `${autoCount} auto-approved at ≥ ${MAPPING_THRESHOLD.toFixed(2)}; ${reviewCount} queued for steward sign-off.`,
      proposer: "model:edaip_mapping",
    });
    toast.success(`Queued batch ${id} under gate G6`);
  };

  const alternatesForSelected = selected
    ? (ALTERNATES[selected.source] ?? [
        { target: selected.target, confidence: selected.confidence },
        { target: `${selected.target}_alt`, confidence: Math.max(0.12, selected.confidence - 0.19) },
      ])
    : [];

  return (
    <StageFrame
      id="mapping"
      actions={
        <Button onClick={proposeAllPending}>
          <Check aria-hidden /> Queue {reviewCount} mappings (G6)
        </Button>
      }
    >
      <div className="grid gap-4 rounded-lg border border-border bg-surface p-4 sm:grid-cols-3">
        <div>
          <p className="text-caption text-muted-foreground">Auto-approve threshold</p>
          <p className="mt-1 font-mono text-section tabular">{MAPPING_THRESHOLD.toFixed(2)}</p>
        </div>
        <div>
          <p className="text-caption text-muted-foreground">Auto-approved by rule</p>
          <p className="mt-1 font-mono text-section tabular">{formatInt(autoCount)}</p>
        </div>
        <div>
          <p className="text-caption text-muted-foreground">Waiting for human review</p>
          <p className="mt-1 font-mono text-section tabular">{formatInt(reviewCount)}</p>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={rows}
        density={density}
        onRowClick={openRow}
        rowLabel={(r) => `Inspect mapping ${r.source} to ${r.target}`}
        height={440}
        caption="Schema column mappings"
        toolbar={
          <span className="inline-flex items-center gap-2 text-small text-muted-foreground">
            <GitMerge aria-hidden className="size-4" />
            Real scores from bundled model on LEG_* → LP_* fixtures · click a row to inspect alternates
          </span>
        }
      />

      <Drawer open={selected !== null} onOpenChange={(o) => !o && setSelected(null)}>
        <DrawerContent size="md">
          <DrawerHeader>
            <DrawerTitle className="font-mono text-subsection">{selected?.source}</DrawerTitle>
            <DrawerDescription>
              Proposed target <span className="font-mono">{selected?.target}</span>
            </DrawerDescription>
          </DrawerHeader>
          {selected ? (
            <DrawerBody className="space-y-5">
              <div className="space-y-1.5">
                <p className="text-caption text-muted-foreground">Combined match score (auto-approve at {MAPPING_THRESHOLD.toFixed(2)})</p>
                <ConfidenceMeter value={selected.confidence} threshold={MAPPING_THRESHOLD} />
              </div>

              <dl className="grid grid-cols-2 gap-3 rounded-md border border-border bg-surface-2 p-3 text-small">
                <div>
                  <dt className="text-caption text-muted-foreground">ML data agreement (0.60)</dt>
                  <dd className="font-mono font-medium tabular">{formatScore(selected.ml)}</dd>
                </div>
                <div>
                  <dt className="text-caption text-muted-foreground">Name similarity (0.25)</dt>
                  <dd className="font-mono font-medium tabular">{formatScore(selected.name)}</dd>
                </div>
              </dl>

              <div className="space-y-1.5">
                <Label htmlFor="alt-target">Choose target column (ranked alternates)</Label>
                <Select value={overrideTarget} onValueChange={setOverrideTarget}>
                  <SelectTrigger id="alt-target">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {alternatesForSelected.map((a) => (
                      <SelectItem key={a.target} value={a.target}>
                        {a.target} ({a.confidence.toFixed(3)})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </DrawerBody>
          ) : null}
          <DrawerFooter>
            <Button onClick={proposeSingle}>
              <Check aria-hidden /> Propose mapping (G6)
            </Button>
          </DrawerFooter>
        </DrawerContent>
      </Drawer>
    </StageFrame>
  );
}
