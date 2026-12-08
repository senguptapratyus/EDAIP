"use client";

import { ArrowRight, Info } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { PageHeader } from "@/components/feedback/states";
import { LayerChip } from "@/components/status/layer-chip";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Stepper, type StepStatus } from "@/components/ui/stepper";
import type { TabId } from "@/lib/feature-flags";
import { nextStage, STAGE_TABS, tabById } from "@/lib/nav";
import { useWorkspace } from "@/lib/workspace";

/**
 * Shared frame for every stage page (Stages 1–10):
 * - Header with stage/gate eyebrow, active dataset LayerChip, and "Next: <stage>" action
 * - Ten-stage Stepper showing position on the path
 * - Honest workspace banner stating when sample Harbour Mutual data is shown
 */
export function StageFrame({
  id,
  actions,
  hideNext,
  children,
}: {
  id: TabId;
  actions?: ReactNode;
  hideNext?: boolean;
  children: ReactNode;
}) {
  const tab = tabById(id);
  const next = nextStage(id);
  const { activeDataset, activeStage, demoMode } = useWorkspace();

  const currentIdx = STAGE_TABS.findIndex((t) => t.id === id);
  const datasetIdx = STAGE_TABS.findIndex((t) => t.id === activeStage);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={tab.stage !== undefined ? `Stage ${tab.stage} of 10 · gate ${tab.gates[0]}` : undefined}
        title={tab.label}
        description={tab.description}
        meta={
          <div className="flex flex-wrap items-center gap-2">
            <LayerChip layer={activeDataset.layer} version={activeDataset.version} />
            <Badge variant="outline" size="md">
              {demoMode ? "Harbour Mutual sample" : `Phase ${tab.phase} preview`}
            </Badge>
          </div>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {actions}
            {!hideNext && next ? (
              <Button variant="outline" asChild>
                <Link href={next.href}>
                  Next: {next.label} <ArrowRight aria-hidden />
                </Link>
              </Button>
            ) : null}
          </div>
        }
      />

      {tab.stage !== undefined ? (
        <Stepper
          aria-label="The ten stages"
          steps={STAGE_TABS.map((t, i) => {
            let status: StepStatus = "upcoming";
            if (t.id === id) status = "current";
            else if (i < currentIdx || (datasetIdx > i && t.id !== "ocr")) status = "done";
            else if (t.id === "ocr" && activeDataset.id === "ds-cust") status = "skipped";
            return {
              id: t.id,
              label: t.label,
              hint: t.gates[0],
              href: t.href,
              status,
            };
          })}
        />
      ) : null}

      <div
        role="note"
        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-2.5 text-small text-muted-foreground"
      >
        <div className="flex items-center gap-2">
          <Info aria-hidden className="size-4 shrink-0 text-info" />
          <span>
            Active dataset:{" "}
            <span className="font-medium text-foreground">{activeDataset.name}</span>{" "}
            <span className="font-mono text-caption">({activeDataset.table})</span>. Proposals created here queue in the
            Review Center under gate <span className="font-mono text-foreground">{tab.gates[0]}</span>; backend phase{" "}
            {tab.phase} endpoints will persist stage artifacts to PostgreSQL &amp; MinIO.
          </span>
        </div>
        <Link href="/reviews" className="shrink-0 text-small font-medium text-brand hover:underline">
          Open Review Center →
        </Link>
      </div>

      {children}
    </div>
  );
}
