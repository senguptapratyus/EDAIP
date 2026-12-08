"use client";

import { ClipboardCheck, Menu, Search, UserRound } from "lucide-react";
import Link from "next/link";

import { Stepper, type StepStatus } from "@/components/ui/stepper";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useDatasets, useReviewSummary } from "@/lib/api/hooks";
import { STAGE_TABS } from "@/lib/nav";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";

import { ThemeToggle } from "./theme-toggle";

/** Map a dataset's current stage onto the ten-stage tracker. */
function stageSteps(current: string | undefined) {
  const index = STAGE_TABS.findIndex((t) => t.id === current);
  return STAGE_TABS.map((t, i) => ({
    id: t.id,
    label: t.label,
    hint: t.gates[0],
    href: t.href,
    status: (index < 0 ? "upcoming" : i < index ? "done" : i === index ? "current" : "upcoming") as StepStatus,
  }));
}

/**
 * Top bar: current dataset and where it is on the path, the Review Center with its pending
 * count (always visible), the command palette, theme and reviewer.
 */
export function TopBar({ onOpenMenu, onOpenCommand }: { onOpenMenu: () => void; onOpenCommand: () => void }) {
  const { data: summary } = useReviewSummary();
  const { data: datasets } = useDatasets();
  const [reviewer] = useReviewerName();
  const dataset = datasets?.items[0];
  const pending = summary?.pending ?? 0;

  return (
    <header className="sticky top-0 z-(--z-topbar) flex h-14 items-center gap-4 border-b border-border bg-background px-4 sm:px-6">
      <Button variant="ghost" size="icon" className="lg:hidden" onClick={onOpenMenu} aria-label="Open navigation">
        <Menu aria-hidden />
      </Button>

      <div className="flex min-w-0 flex-1 items-center gap-4">
        <div className="hidden min-w-0 items-baseline gap-2 md:flex">
          <span className="text-caption text-muted-foreground">Dataset</span>
          <span className={cn("truncate text-body font-medium", !dataset && "font-normal text-muted-foreground")}>
            {dataset?.name ?? "None yet"}
          </span>
        </div>
        {dataset ? (
          <Stepper
            steps={stageSteps(dataset.current_stage)}
            labels="current"
            aria-label={`${dataset.name}: stages`}
            className="hidden max-w-md xl:flex"
          />
        ) : null}
      </div>

      <div className="flex items-center gap-1.5">
        <Button
          variant="outline"
          className="hidden w-52 justify-start text-muted-foreground sm:flex"
          onClick={onOpenCommand}
          aria-label="Go to a page or dataset (Ctrl+K)"
        >
          <Search aria-hidden />
          <span className="flex-1 text-left">Go to…</span>
          <Kbd>Ctrl K</Kbd>
        </Button>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="outline" asChild>
              <Link href="/reviews" aria-label={`Review Center, ${pending} pending`}>
                <ClipboardCheck aria-hidden />
                <span className="hidden sm:inline">Reviews</span>
                <span
                  className={cn(
                    "min-w-5 rounded-sm px-1 text-center font-mono text-caption leading-5 tabular",
                    pending ? "bg-brand text-brand-ink" : "bg-surface-2 text-muted-foreground",
                  )}
                >
                  {pending}
                </span>
              </Link>
            </Button>
          </TooltipTrigger>
          <TooltipContent>{pending ? `${pending} waiting for a decision` : "Nothing waiting for you"}</TooltipContent>
        </Tooltip>

        <ThemeToggle />

        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" asChild>
              <Link href="/settings#preferences" aria-label={reviewer ? `Signed in as ${reviewer}` : "Set your reviewer name"}>
                {reviewer ? (
                  <span className="flex size-7 items-center justify-center rounded-full border border-border-strong bg-surface text-caption font-semibold">
                    {reviewer.slice(0, 1).toUpperCase()}
                  </span>
                ) : (
                  <UserRound aria-hidden />
                )}
              </Link>
            </Button>
          </TooltipTrigger>
          <TooltipContent>{reviewer ? `Reviewing as ${reviewer}` : "Set your reviewer name"}</TooltipContent>
        </Tooltip>
      </div>
    </header>
  );
}
