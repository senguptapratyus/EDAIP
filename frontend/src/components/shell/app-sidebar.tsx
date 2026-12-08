"use client";

import { Layers, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useHealth, useReviewSummary } from "@/lib/api/hooks";
import { DESIGN_SYSTEM_TAB, GROUPS, type Tab, TABS, tabForPath } from "@/lib/nav";
import { cn } from "@/lib/utils";

function NavItem({ tab, active, collapsed, badge }: { tab: Tab; active: boolean; collapsed: boolean; badge?: number }) {
  const planned = tab.status === "planned";
  const Icon = tab.icon;
  const link = (
    <Link
      href={tab.href}
      aria-current={active ? "page" : undefined}
      aria-label={collapsed ? `${tab.label}${planned ? " (planned)" : ""}` : undefined}
      className={cn(
        "group relative flex h-8 items-center gap-3 rounded-lg px-3 text-sm outline-none",
        "focus-visible:ring-2 focus-visible:ring-ring",
        active
          ? "bg-sidebar-accent font-medium text-foreground"
          : "text-sidebar-foreground/80 hover:bg-sidebar-accent/70 hover:text-foreground",
        planned && !active && "text-muted-foreground",
        collapsed && "justify-center px-0",
      )}
    >
      {active ? <span aria-hidden className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-primary" /> : null}
      <Icon aria-hidden className={cn("size-4 shrink-0", active ? "text-primary" : planned ? "opacity-60" : "")} />
      {!collapsed ? (
        <>
          <span className="truncate">{tab.label}</span>
          {planned ? (
            <span className="ml-auto rounded-full border border-border px-1.5 py-px text-[0.6875rem] font-medium text-muted-foreground">
              Planned
            </span>
          ) : badge ? (
            <span className="ml-auto min-w-5 rounded-full bg-primary px-1.5 text-center text-[0.6875rem] font-semibold leading-5 text-primary-foreground tabular">
              {badge > 99 ? "99+" : badge}
            </span>
          ) : null}
        </>
      ) : badge ? (
        <span aria-hidden className="absolute top-1.5 right-2 size-2 rounded-full bg-primary" />
      ) : null}
    </Link>
  );
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right" className="max-w-64">
        <p className="font-medium">
          {tab.label}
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
      href="/admin"
      className={cn(
        "flex h-8 min-w-0 flex-1 items-center gap-2.5 rounded-lg px-3 text-xs text-muted-foreground outline-none",
        "hover:bg-sidebar-accent/70 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring",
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
  return (
    <nav aria-label="Main" className="flex min-h-0 flex-1 flex-col gap-3.5 overflow-y-auto px-3 py-2" onClick={onNavigate}>
      {GROUPS.map((group) => (
        <div key={group} className="flex flex-col gap-0.5">
          {!collapsed ? (
            <p className="px-3 pb-0.5 text-[0.6875rem] font-semibold tracking-wider text-muted-foreground uppercase">
              {group}
            </p>
          ) : (
            <div aria-hidden className="mx-3 mb-1 h-px bg-sidebar-border first:hidden" />
          )}
          {TABS.filter((t) => t.group === group).map((tab) => (
            <NavItem
              key={tab.id}
              tab={tab}
              active={active?.id === tab.id}
              collapsed={collapsed}
              badge={tab.id === "reviews" ? summary?.pending : undefined}
            />
          ))}
        </div>
      ))}
    </nav>
  );
}

const FOOTER_ICON =
  "flex size-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground outline-none hover:bg-sidebar-accent/70 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring";

export function AppSidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const pathname = usePathname();
  const DsIcon = DESIGN_SYSTEM_TAB.icon;
  return (
    <aside
      className={cn(
        "sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-sidebar-border bg-sidebar lg:flex",
        "transition-[width] duration-200 ease-out motion-reduce:transition-none",
        collapsed ? "w-[4.5rem]" : "w-64",
      )}
    >
      <div className={cn("flex h-16 items-center gap-2.5 px-5", collapsed && "justify-center px-0")}>
        <Link href="/" className="flex items-center gap-2.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <Layers aria-hidden className="size-4" />
          </span>
          {!collapsed ? (
            <span className="leading-tight">
              <span className="block text-sm font-semibold">EDAIP</span>
              <span className="block text-[0.6875rem] text-muted-foreground">Data &amp; AI Intelligence</span>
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
              {collapsed ? <PanelLeftOpen aria-hidden className="size-4" /> : <PanelLeftClose aria-hidden className="size-4" />}
            </button>
          </TooltipTrigger>
          <TooltipContent side={collapsed ? "right" : "top"}>{collapsed ? "Expand sidebar" : "Collapse sidebar"}</TooltipContent>
        </Tooltip>
      </div>
    </aside>
  );
}
