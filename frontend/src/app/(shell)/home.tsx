"use client";

import {
  Activity,
  ArrowRight,
  ClipboardCheck,
  Database,
  FileLock2,
  HeartPulse,
  Hand,
  type LucideIcon,
  MessageSquareLock,
  Sigma,
} from "lucide-react";
import Link from "next/link";

import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback/states";
import { GateBadge, ReviewStatusBadge, StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAudit, useDatasets, useHealth, useReviews, useReviewSummary } from "@/lib/api/hooks";
import { formatInt, formatRelative } from "@/lib/format";
import { GROUPS, TABS } from "@/lib/nav";
import { cn } from "@/lib/utils";

function StatTile({
  icon: Icon,
  label,
  value,
  hint,
  href,
  loading,
}: {
  icon: LucideIcon;
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  href?: string;
  loading?: boolean;
}) {
  const body = (
    <>
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">{label}</p>
        <Icon aria-hidden className="size-4 text-muted-foreground" />
      </div>
      <div className="mt-3 text-3xl font-semibold tracking-tight tabular">
        {loading ? <Skeleton className="h-9 w-16" /> : value}
      </div>
      {hint ? <div className="mt-1 text-xs text-muted-foreground">{hint}</div> : null}
    </>
  );
  const cls = "block rounded-xl border border-border bg-surface p-6 shadow-soft";
  return href ? (
    <Link href={href} className={cn(cls, "outline-none hover:border-input/60 focus-visible:ring-2 focus-visible:ring-ring")}>
      {body}
    </Link>
  ) : (
    <div className={cls}>{body}</div>
  );
}

const PRINCIPLES: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: Hand, title: "AI proposes, you approve", text: "Every change waits in the Review Center for a person or a fixed rule." },
  { icon: FileLock2, title: "Raw data never changes", text: "Bronze is immutable; each cleaning run makes a new Silver version you can roll back." },
  { icon: Sigma, title: "Numbers you can trust", text: "Report figures come only from stored queries and are checked before publishing." },
  { icon: MessageSquareLock, title: "Chat can't change data", text: "Read-only questions on Gold tables; change requests become proposals." },
];

export function Home() {
  const summary = useReviewSummary();
  const pending = useReviews("pending");
  const audit = useAudit();
  const datasets = useDatasets();
  const health = useHealth();

  const healthTone = health.isError ? "danger" : health.data?.status === "ok" ? "success" : "warning";
  const healthLabel = health.isError ? "Unreachable" : health.data?.status === "ok" ? "All running" : "Degraded";

  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-2xl font-semibold tracking-tight">Welcome to EDAIP</h1>
        <p className="mt-1.5 max-w-2xl text-sm text-muted-foreground">
          Describe a topic, collect open data, and turn it into trusted analysis, with a person approving every step that changes data.
        </p>
      </section>

      <section aria-label="Overview" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          icon={ClipboardCheck}
          label="Waiting for review"
          value={formatInt(summary.data?.pending)}
          loading={summary.isLoading}
          href="/reviews"
          hint={<span className="inline-flex items-center gap-1">Open Review Center <ArrowRight aria-hidden className="size-3" /></span>}
        />
        <StatTile icon={Database} label="Datasets" value={formatInt(datasets.data?.total)} loading={datasets.isLoading} hint="Ingestion arrives in phase 1" />
        <StatTile icon={Activity} label="Audit entries" value={formatInt(audit.data?.total)} loading={audit.isLoading} href="/audit" hint="Append-only and tamper-evident" />
        <StatTile
          icon={HeartPulse}
          label="Services"
          value={<StatusBadge tone={healthTone} label={healthLabel} className="h-7 text-sm" />}
          loading={health.isLoading}
          href="/admin"
          hint="Database, storage, queue"
        />
      </section>

      <section aria-labelledby="journey" className="rounded-xl border border-border bg-surface p-6 shadow-soft">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="journey" className="text-base font-semibold">Your data journey</h2>
          <p className="text-xs text-muted-foreground">Stages light up as each delivery phase ships</p>
        </div>
        <ol className="mt-5 grid gap-4 md:grid-cols-3">
          {GROUPS.filter((g) => ["Collect", "Prepare", "Deliver"].includes(g)).map((group, gi) => (
            <li key={group} className="rounded-lg bg-surface-2/60 p-4">
              <p className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                {gi + 1}. {group}
              </p>
              <ul className="mt-3 space-y-1">
                {TABS.filter((t) => t.group === group).map((t) => {
                  const Icon = t.icon;
                  return (
                    <li key={t.id}>
                      <Link
                        href={t.href}
                        className="flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm outline-none hover:bg-surface focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        <Icon aria-hidden className={cn("size-4", t.status === "planned" ? "text-muted-foreground" : "text-primary")} />
                        <span className={t.status === "planned" ? "text-muted-foreground" : ""}>{t.label}</span>
                        <span className="ml-auto text-xs text-muted-foreground tabular">
                          {t.status === "planned" ? `phase ${t.phase}` : "ready"}
                        </span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
        </ol>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section aria-labelledby="attention" className="rounded-xl border border-border bg-surface p-6 shadow-soft">
          <div className="mb-4 flex items-center justify-between">
            <h2 id="attention" className="text-base font-semibold">Needs your attention</h2>
            <Button variant="ghost" size="sm" asChild>
              <Link href="/reviews">View all <ArrowRight aria-hidden /></Link>
            </Button>
          </div>
          {pending.isError ? (
            <ErrorState title="Could not load reviews" error={pending.error} onRetry={() => pending.refetch()} />
          ) : pending.isLoading ? (
            <ListSkeleton rows={3} />
          ) : pending.data?.items.length ? (
            <ul className="divide-y divide-border">
              {pending.data.items.slice(0, 5).map((i) => (
                <li key={i.id} className="flex items-center gap-3 py-3">
                  <GateBadge gate={i.gate} />
                  <Link href="/reviews" className="min-w-0 flex-1 truncate text-sm hover:underline">{i.title}</Link>
                  <ReviewStatusBadge status={i.status} />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState icon={ClipboardCheck} title="Nothing waiting" description="New proposals from any stage will show up here." className="py-8" />
          )}
        </section>

        <section aria-labelledby="recent" className="rounded-xl border border-border bg-surface p-6 shadow-soft">
          <div className="mb-4 flex items-center justify-between">
            <h2 id="recent" className="text-base font-semibold">Recent activity</h2>
            <Button variant="ghost" size="sm" asChild>
              <Link href="/audit">Audit log <ArrowRight aria-hidden /></Link>
            </Button>
          </div>
          {audit.isError ? (
            <ErrorState title="Could not load activity" error={audit.error} onRetry={() => audit.refetch()} />
          ) : audit.isLoading ? (
            <ListSkeleton rows={3} />
          ) : audit.data?.items.length ? (
            <ul className="divide-y divide-border">
              {audit.data.items.slice(0, 6).map((e) => (
                <li key={e.id} className="flex items-center gap-3 py-3 text-sm">
                  <span className="shrink-0 font-medium whitespace-nowrap">{e.actor}</span>
                  <span className="min-w-0 truncate text-muted-foreground">{e.action.replace("review.", "").replace("_", "-")} · {String((e.details as Record<string, unknown>).title ?? e.entity_type)}</span>
                  <span className="ml-auto shrink-0 text-xs text-muted-foreground">{formatRelative(e.occurred_at)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState icon={Activity} title="No activity yet" description="Every decision and change will be recorded." className="py-8" />
          )}
        </section>
      </div>

      <section aria-labelledby="principles">
        <h2 id="principles" className="mb-4 text-base font-semibold">How EDAIP keeps you in control</h2>
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {PRINCIPLES.map((p) => (
            <li key={p.title} className="rounded-xl border border-border p-5">
              <p.icon aria-hidden className="size-5 text-primary" />
              <p className="mt-3 text-sm font-medium">{p.title}</p>
              <p className="mt-1 text-sm text-muted-foreground">{p.text}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
