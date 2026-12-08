"use client";

import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useHealth, useReviewSummary } from "@/lib/api/hooks";
import { DESIGN_SYSTEM_TAB, GROUPS, type Tab, TABS, tabForPath } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

import { BrandMark } from "./brand-mark";

function NavItem({ tab, active, collapsed, badge }: { tab: Tab; active: boolean; collapsed: boolean; badge?: number }) {
  const planned = tab.status === "planned";
  const Icon = tab.icon;
  const lead =
    tab.stage !== undefined ? (
      <span
        aria-hidden
        className={cn(
          "w-5 shrink-0 text-center font-mono text-caption tabular",
          active ? "text-brand" : "text-muted-foreground",
        )}
      >
        {String(tab.stage).padStart(2, "0")}
      </span>
    ) : (
      <Icon aria-hidden className={cn("size-4 shrink-0", active ? "text-brand" : "text-muted-foreground")} />
    );
  const link = (
    <Link
      href={tab.href}
      aria-current={active ? "page" : undefined}
      aria-label={collapsed ? `${tab.label}${planned ? " (planned)" : ""}${badge ? `, ${badge} pending` : ""}` : undefined}
      className={cn(
        "relative flex h-8 items-center gap-2.5 rounded-md px-2.5 text-body",
        active ? "bg-sidebar-accent font-medium text-foreground" : "text-foreground hover:bg-sidebar-accent",
        planned && !active && "text-muted-foreground",
        collapsed && "justify-center px-0",
      )}
    >
      {active ? <span aria-hidden className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-brand" /> : null}
      {lead}
      {!collapsed ? (
        <>
          <span className="truncate">{tab.label}</span>
          {badge ? (
            <span className="ml-auto min-w-5 rounded-sm bg-brand px-1.5 text-center font-mono text-caption leading-5 text-brand-ink tabular">
              {badge > 99 ? "99+" : badge}
              <span className="sr-only"> pending</span>
            </span>
          ) : planned ? (
            <span className="ml-auto text-overline text-muted-foreground">Planned</span>
          ) : null}
        </>
      ) : badge ? (
        <span aria-hidden className="absolute top-1 right-1.5 size-2 rounded-full bg-brand" />
      ) : null}
    </Link>
  );
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right" className="max-w-64">
        <p className="font-medium">
          {tab.stage !== undefined ? `${tab.stage}. ` : ""}
          {tab.label}
          {tab.gates.length === 1 ? ` · ${tab.gates[0]}` : ""}
          {planned ? ` · Planned (phase ${tab.phase})` : ""}
        </p>
        <p className="opacity-80">{tab.description}</p>
      </TooltipContent>
    </Tooltip>
  );
}

function HealthIndicator({ collapsed }: { collapsed: boolean }) {
  const { data, isError, isLoading } = useHealth();
  const state = isLoading ? "checking" : isError || !data ? "offline" : data.status;
  const label = {
    checking: "Checking services…",
    offline: "Backend unreachable",
    ok: "All services running",
    degraded: "Some services degraded",
  }[state];
  const dot = { checking: "bg-muted-foreground", offline: "bg-danger", ok: "bg-success", degraded: "bg-warning" }[state];
  return (
    <Link
      href="/settings"
      className={cn(
        "flex h-8 min-w-0 flex-1 items-center gap-2 rounded-md px-2.5 text-caption text-muted-foreground",
        "hover:bg-sidebar-accent hover:text-foreground",
        collapsed && "w-full flex-none justify-center px-0",
      )}
      aria-label={`Service status: ${label}`}
    >
      <span aria-hidden className={cn("size-2 shrink-0 rounded-full", dot)} />
      {!collapsed ? <span className="truncate">{label}</span> : null}
    </Link>
  );
}

export function SidebarNav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const active = tabForPath(pathname);
  const { data: summary } = useReviewSummary();
  const { demoMode, pendingDemoCount } = useWorkspace();
  const pendingCount = (summary?.pending ?? 0) + (demoMode ? pendingDemoCount : 0);
  return (
    <nav aria-label="Main" className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-2.5 py-2" onClick={onNavigate}>
      {GROUPS.map((group) => (
        <div key={group} className="flex flex-col gap-px" role="group" aria-label={group}>
          {group === "Overview" ? null : !collapsed ? (
            <p aria-hidden className="px-2.5 pb-1 text-overline text-muted-foreground uppercase">
              {group}
            </p>
          ) : (
            <div aria-hidden className="mx-2 mb-1 h-px bg-sidebar-border" />
          )}
          {TABS.filter((t) => t.group === group).map((tab) => (
            <NavItem
              key={tab.id}
              tab={tab}
              active={active?.id === tab.id}
              collapsed={collapsed}
              badge={tab.id === "reviews" ? pendingCount : undefined}
            />
          ))}
        </div>
      ))}
    </nav>
  );
}

const FOOTER_ICON =
  "flex size-8 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-sidebar-accent hover:text-foreground";

export function AppSidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const pathname = usePathname();
  const DsIcon = DESIGN_SYSTEM_TAB.icon;
  return (
    <aside
      className={cn(
        "sticky top-0 z-(--z-sidebar) hidden h-dvh shrink-0 flex-col border-r border-sidebar-border bg-sidebar lg:flex",
        "transition-[width] duration-200 ease-standard motion-reduce:transition-none",
        collapsed ? "w-16" : "w-64",
      )}
    >
      <div className={cn("flex h-14 items-center px-4", collapsed && "justify-center px-0")}>
        <Link href="/" className="flex items-center gap-2.5 rounded-md">
          <BrandMark />
          {!collapsed ? (
            <span className="leading-tight">
              <span className="block text-body font-semibold tracking-wide">EDAIP</span>
              <span className="block text-caption text-muted-foreground">Data you can trust</span>
            </span>
          ) : (
            <span className="sr-only">EDAIP home</span>
          )}
        </Link>
      </div>
      <SidebarNav collapsed={collapsed} />
      <div className={cn("flex items-center gap-1 border-t border-sidebar-border p-2", collapsed && "flex-col")}>
        <HealthIndicator collapsed={collapsed} />
        <Tooltip>
          <TooltipTrigger asChild>
            <Link
              href={DESIGN_SYSTEM_TAB.href}
              aria-current={pathname === DESIGN_SYSTEM_TAB.href ? "page" : undefined}
              aria-label={DESIGN_SYSTEM_TAB.label}
              className={cn(FOOTER_ICON, pathname === DESIGN_SYSTEM_TAB.href && "bg-sidebar-accent text-foreground")}
            >
              <DsIcon aria-hidden className="size-4" />
            </Link>
          </TooltipTrigger>
          <TooltipContent side={collapsed ? "right" : "top"}>{DESIGN_SYSTEM_TAB.label}</TooltipContent>
        </Tooltip>
        <Tooltip>
          <TooltipTrigger asChild>
            <button
              type="button"
              onClick={onToggle}
              className={FOOTER_ICON}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            >
              {collapsed ? (
                <PanelLeftOpen aria-hidden className="size-4" />
              ) : (
                <PanelLeftClose aria-hidden className="size-4" />
              )}
            </button>
          </TooltipTrigger>
          <TooltipContent side={collapsed ? "right" : "top"}>{collapsed ? "Expand sidebar" : "Collapse sidebar"}</TooltipContent>
        </Tooltip>
      </div>
    </aside>
  );
}
