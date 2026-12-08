"use client";

import { ChevronDown, ClipboardCheck, HelpCircle, Menu, Search, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { LayerChip } from "@/components/status/layer-chip";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Kbd } from "@/components/ui/kbd";
import { Stepper, type StepStatus } from "@/components/ui/stepper";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useDatasets, useReviewSummary } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";
import { STAGE_TABS } from "@/lib/nav";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

import { ThemeToggle } from "./theme-toggle";

/** Map a dataset's current stage onto the ten-stage tracker. */
function stageSteps(current: string | undefined, skipOcr?: boolean) {
  const index = STAGE_TABS.findIndex((t) => t.id === current);
  return STAGE_TABS.map((t, i) => ({
    id: t.id,
    label: t.label,
    hint: t.gates[0],
    href: t.href,
    status: (skipOcr && t.id === "ocr"
      ? "skipped"
      : index < 0
        ? "upcoming"
        : i < index
          ? "done"
          : i === index
            ? "current"
            : "upcoming") as StepStatus,
  }));
}

/**
 * Top bar: current dataset (with layer chip and switcher) and where it is on the path, the
 * Review Center with its pending count (always visible), the command palette, shortcuts, theme
 * and reviewer.
 */
export function TopBar({
  onOpenMenu,
  onOpenCommand,
  onOpenShortcuts,
}: {
  onOpenMenu: () => void;
  onOpenCommand: () => void;
  onOpenShortcuts: () => void;
}) {
  const router = useRouter();
  const { data: summary } = useReviewSummary();
  const { data: datasets } = useDatasets();
  const [reviewer] = useReviewerName();
  const {
    demoMode,
    datasets: demoDatasets,
    activeDataset,
    activeStage,
    datasetStages,
    pendingDemoCount,
    setActiveDatasetId,
  } = useWorkspace();

  const liveDataset = datasets?.items[0];
  const shownName = liveDataset?.name ?? (demoMode ? activeDataset.name : undefined);
  const shownStage = liveDataset?.current_stage ?? (demoMode ? activeStage : undefined);
  const livePending = summary?.pending ?? 0;
  const pending = livePending + (demoMode ? pendingDemoCount : 0);

  return (
    <header className="sticky top-0 z-(--z-topbar) flex h-14 items-center gap-4 border-b border-border bg-background px-4 sm:px-6">
      <Button variant="ghost" size="icon" className="lg:hidden" onClick={onOpenMenu} aria-label="Open navigation">
        <Menu aria-hidden />
      </Button>

      <div className="flex min-w-0 flex-1 items-center gap-4">
        {liveDataset ? (
          <div className="hidden min-w-0 items-center gap-2 md:flex">
            <span className="text-caption text-muted-foreground">Dataset</span>
            <span className="truncate text-body font-medium">{liveDataset.name}</span>
          </div>
        ) : demoMode ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="sm" className="hidden min-w-0 gap-2 px-2 md:inline-flex">
                <span className="text-caption text-muted-foreground">Dataset</span>
                <span className="max-w-36 truncate text-body font-medium">{activeDataset.name}</span>
                <LayerChip layer={activeDataset.layer} version={activeDataset.version} />
                <ChevronDown aria-hidden className="size-3.5 text-muted-foreground" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-72">
              <DropdownMenuLabel>Harbour Mutual workspace</DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuRadioGroup
                value={activeDataset.id}
                onValueChange={(id) => {
                  setActiveDatasetId(id);
                  const targetStage = STAGE_TABS.find((s) => s.id === (datasetStages[id] ?? "quality"));
                  if (targetStage) router.push(targetStage.href);
                }}
              >
                {demoDatasets.map((d) => (
                  <DropdownMenuRadioItem key={d.id} value={d.id} className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium">{d.name}</span>
                    <span className="ml-auto flex items-center gap-2">
                      <span className="font-mono text-caption text-muted-foreground tabular">{formatInt(d.rows)}</span>
                      <LayerChip layer={d.layer} version={d.version} />
                    </span>
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : (
          <div className="hidden min-w-0 items-baseline gap-2 md:flex">
            <span className="text-caption text-muted-foreground">Dataset</span>
            <span className="truncate text-body font-normal text-muted-foreground">None yet</span>
          </div>
        )}

        {shownName && shownStage ? (
          <Stepper
            steps={stageSteps(shownStage, !liveDataset && activeDataset.id === "ds-cust")}
            labels="current"
            aria-label={`${shownName}: stages`}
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
          <TooltipContent>
            {pending
              ? `${pending} waiting for a decision${demoMode && pendingDemoCount ? ` (${livePending} API · ${pendingDemoCount} demo)` : ""}`
              : "Nothing waiting for you"}
          </TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" onClick={onOpenShortcuts} aria-label="Keyboard shortcuts">
              <HelpCircle aria-hidden />
            </Button>
          </TooltipTrigger>
          <TooltipContent>
            Keyboard shortcuts <Kbd className="ml-1">?</Kbd>
          </TooltipContent>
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
