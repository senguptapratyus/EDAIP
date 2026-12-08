import { CircleAlert, Lock, type LucideIcon, RefreshCw, WifiOff } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

/**
 * Page header: an optional eyebrow (stage and gate), the title, one line of description, and the
 * page's actions on the right. The primary action goes last so it sits at the far right.
 * `icon` is accepted for the command menu and planned pages but is not drawn: titles carry the page.
 */
export function PageHeader({
  title,
  description,
  eyebrow,
  actions,
  meta,
}: {
  title: string;
  description?: ReactNode;
  eyebrow?: ReactNode;
  icon?: LucideIcon;
  actions?: ReactNode;
  meta?: ReactNode;
}) {
  return (
    <header className="flex flex-col gap-4 border-b border-border pb-5 mb-6 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow ? <p className="mb-1 text-overline text-muted-foreground uppercase">{eyebrow}</p> : null}
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="text-page">{title}</h1>
          {meta}
        </div>
        {description ? <p className="mt-1 max-w-2xl text-body text-muted-foreground">{description}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}

/**
 * Nothing here yet. Says what will appear and how to make it appear, with at most one action.
 * Left-aligned inside a dashed frame so it reads as a space waiting to be filled.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
}: {
  icon: LucideIcon;
  title: string;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex items-start gap-4 rounded-lg border border-dashed border-border-strong px-5 py-6", className)}>
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
      <div className="min-w-0">
        <h3 className="text-subsection">{title}</h3>
        {description ? <p className="mt-1 max-w-prose text-body text-muted-foreground">{description}</p> : null}
        {action ? <div className="mt-4">{action}</div> : null}
      </div>
    </div>
  );
}

/**
 * Something failed. Says what happened, why (if known) and what to do next.
 */
export function ErrorState({
  title = "This could not be loaded",
  error,
  hint = "Try again. If it keeps failing, check Settings → System health.",
  onRetry,
  className,
}: {
  title?: string;
  error?: unknown;
  /** What the person can do about it. */
  hint?: ReactNode;
  onRetry?: () => void;
  className?: string;
}) {
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : undefined;
  return (
    <div role="alert" className={cn("flex items-start gap-3 rounded-lg border border-danger/40 bg-danger-soft px-4 py-3", className)}>
      <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-danger" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-danger">{title}</p>
        {message ? <p className="mt-0.5 text-foreground">{message}</p> : null}
        {hint ? <p className="mt-1 text-small text-muted-foreground">{hint}</p> : null}
      </div>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw aria-hidden /> Try again
        </Button>
      ) : null}
    </div>
  );
}

export function NoPermissionState({ what, owner, className }: { what: string; owner?: string; className?: string }) {
  return (
    <EmptyState
      icon={Lock}
      title={`You can't view ${what}`}
      description={`Your role doesn't include this.${owner ? ` Ask ${owner} for access.` : " Ask an administrator for access."}`}
      className={className}
    />
  );
}

export function OfflineState({ onRetry, className }: { onRetry?: () => void; className?: string }) {
  return (
    <div role="status" className={cn("flex items-start gap-3 rounded-lg border border-warning/40 bg-warning-soft px-4 py-3", className)}>
      <WifiOff aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-warning">You’re offline</p>
        <p className="mt-0.5 text-small text-muted-foreground">
          Showing what was loaded before. Changes can’t be approved until the connection is back.
        </p>
      </div>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RefreshCw aria-hidden /> Reconnect
        </Button>
      ) : null}
    </div>
  );
}

/* Skeletons shaped like what will appear, so the layout doesn't jump when data arrives. */

export function ListSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="divide-y divide-border rounded-lg border border-border bg-surface" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center gap-4 px-4 py-3">
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3.5 w-2/3" />
            <Skeleton className="h-3 w-1/3" />
          </div>
          <Skeleton className="h-5 w-16" />
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 6, columns = 5 }: { rows?: number; columns?: number }) {
  return (
    <div className="overflow-hidden rounded-lg border border-border bg-surface" aria-busy="true" aria-label="Loading table">
      <div className="flex gap-6 border-b border-border bg-surface-2 px-3 py-2.5">
        {Array.from({ length: columns }, (_, i) => (
          <Skeleton key={i} className="h-3 flex-1" />
        ))}
      </div>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} className="flex h-(--row-height) items-center gap-6 border-b border-border px-3 last:border-b-0">
          {Array.from({ length: columns }, (_, c) => (
            <Skeleton key={c} className={cn("h-3 flex-1", c === 0 && "max-w-24")} />
          ))}
        </div>
      ))}
    </div>
  );
}

export function ChartSkeleton({ height = 220 }: { height?: number }) {
  return (
    <div className="flex items-end gap-3 px-2" style={{ height }} aria-busy="true" aria-label="Loading chart">
      {[0.55, 0.8, 0.4, 0.7, 0.9, 0.6, 0.75].map((h, i) => (
        <Skeleton key={i} className="flex-1" style={{ height: `${h * 100}%` }} />
      ))}
    </div>
  );
}
