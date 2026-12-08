"use client";

import { ClipboardCheck, Database, Menu, Search, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useDatasets, useReviewSummary } from "@/lib/api/hooks";
import { tabForPath } from "@/lib/nav";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";

import { ThemeToggle } from "./theme-toggle";

function Pill({ icon: Icon, label, value, muted }: { icon: typeof Database; label: string; value: string; muted?: boolean }) {
  return (
    <div className="hidden h-8 items-center gap-2 rounded-lg border border-border bg-surface px-3 text-xs md:flex">
      <Icon aria-hidden className="size-3.5 text-muted-foreground" />
      <span className="text-muted-foreground">{label}</span>
      <span className={cn("max-w-40 truncate font-medium", muted && "font-normal text-muted-foreground")}>{value}</span>
    </div>
  );
}

export function TopBar({ onOpenMenu, onOpenCommand }: { onOpenMenu: () => void; onOpenCommand: () => void }) {
  const pathname = usePathname();
  const tab = tabForPath(pathname);
  const { data: summary } = useReviewSummary();
  const { data: datasets } = useDatasets();
  const [reviewer] = useReviewerName();
  const dataset = datasets?.items[0];
  const pending = summary?.pending ?? 0;

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border bg-background/85 px-4 backdrop-blur-md sm:px-6">
      <Button variant="ghost" size="icon" className="lg:hidden" onClick={onOpenMenu} aria-label="Open navigation">
        <Menu aria-hidden />
      </Button>

      <div className="flex min-w-0 items-center gap-3">
        <p className="truncate text-sm font-medium">{tab?.label ?? "EDAIP"}</p>
        <Pill icon={Database} label="Dataset" value={dataset?.name ?? "None yet"} muted={!dataset} />
        <Pill icon={ClipboardCheck} label="Stage" value={dataset ? dataset.current_stage : "—"} muted={!dataset} />
      </div>

      <div className="ml-auto flex items-center gap-1.5">
        <Button
          variant="outline"
          className="hidden w-56 justify-start text-muted-foreground sm:flex"
          onClick={onOpenCommand}
          aria-label="Search pages (Ctrl+K)"
        >
          <Search aria-hidden />
          <span className="flex-1 text-left">Go to…</span>
          <kbd className="rounded border border-border bg-surface-2 px-1.5 font-sans text-[0.6875rem]">Ctrl K</kbd>
        </Button>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant={pending ? "secondary" : "ghost"} asChild>
              <Link href="/reviews" aria-label={`Review Center, ${pending} pending`}>
                <ClipboardCheck aria-hidden />
                <span className="hidden sm:inline">Reviews</span>
                <span
                  className={cn(
                    "min-w-5 rounded-full px-1.5 text-center text-xs font-semibold leading-5 tabular",
                    pending ? "bg-primary text-primary-foreground" : "bg-surface-2 text-muted-foreground",
                  )}
                >
                  {pending}
                </span>
              </Link>
            </Button>
          </TooltipTrigger>
          <TooltipContent>{pending ? `${pending} item(s) waiting for a decision` : "Nothing waiting for you"}</TooltipContent>
        </Tooltip>

        <ThemeToggle />

        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" asChild>
              <Link href="/admin#preferences" aria-label={reviewer ? `Signed in as ${reviewer}` : "Set your reviewer name"}>
                {reviewer ? (
                  <span className="flex size-7 items-center justify-center rounded-full bg-primary-soft text-xs font-semibold text-primary">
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
