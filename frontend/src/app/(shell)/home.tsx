"use client";

import { Activity, ArrowRight, ClipboardCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";

import { EmptyState, ErrorState, ListSkeleton, PageHeader } from "@/components/feedback/states";
import { LayerChip, layerRule } from "@/components/status/layer-chip";
import { GateBadge, ReviewStatusBadge, StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Time } from "@/components/ui/time";
import { useAudit, useDatasets, useHealth, useReviews, useReviewSummary } from "@/lib/api/hooks";
import { formatInt, formatNumber } from "@/lib/format";
import { STAGE_TABS } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

/** One cell of the summary ledger: label above, figure below. The first cell is the headline. */
function Figure({
  label,
  value,
  hint,
  href,
  loading,
  primary,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  href?: string;
  loading?: boolean;
  primary?: boolean;
}) {
  const body = (
    <>
      <dt className="text-small text-muted-foreground">{label}</dt>
      <dd className={cn("mt-1 tabular", typeof value === "string" && "font-mono", primary ? "text-figure" : "text-section")}>
        {loading ? <Skeleton className={primary ? "h-10 w-16" : "h-7 w-12"} /> : value}
      </dd>
      {hint ? <dd className="mt-0.5 text-caption text-muted-foreground">{hint}</dd> : null}
    </>
  );
  return (
    <div className={cn("px-5 py-4", primary && "bg-brand-soft")}>
      {href ? (
        <Link href={href} className="block rounded-xs">
          {body}
        </Link>
      ) : (
        body
      )}
    </div>
  );
}

function SectionHead({ id, title, link }: { id: string; title: string; link?: { href: string; label: string } }) {
  return (
    <div className="mb-3 flex items-baseline justify-between border-b border-border-strong pb-2">
      <h2 id={id} className="text-section">
        {title}
      </h2>
      {link ? (
        <Link href={link.href} className="text-small text-brand hover:underline">
          {link.label}
        </Link>
      ) : null}
    </div>
  );
}

export function Home() {
  const router = useRouter();
  const summary = useReviewSummary();
  const pending = useReviews("pending");
  const audit = useAudit();
  const datasets = useDatasets();
  const health = useHealth();
  const {
    demoMode,
    setDemoMode,
    datasets: demoDatasets,
    activeDataset,
    setActiveDatasetId,
    datasetStages,
    demoReviews,
    pendingDemoCount,
    demoAudit,
  } = useWorkspace();

  const healthTone = health.isError ? "danger" : health.data?.status === "ok" ? "success" : "warning";
  const healthLabel = health.isError ? "Unreachable" : health.data?.status === "ok" ? "All running" : "Degraded";

  const liveDatasetsCount = datasets.data?.total ?? 0;
  const shownDatasetsCount = liveDatasetsCount > 0 ? liveDatasetsCount : demoMode ? demoDatasets.length : 0;
  const shownPendingCount = (summary.data?.pending ?? 0) + (demoMode ? pendingDemoCount : 0);
  const shownAuditCount = (audit.data?.total ?? 0) || (demoMode ? demoAudit.length : 0);

  const pendingDemoItems = demoReviews.filter((r) => r.status === "pending");

  return (
    <div className="space-y-8">
      <PageHeader
        title="Home"
        description="Where your data stands and what is waiting for a decision."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {!demoMode ? (
              <Button variant="outline" onClick={() => setDemoMode(true)}>
                <Sparkles aria-hidden /> Load Harbour Mutual demo
              </Button>
            ) : null}
            <Button asChild>
              <Link href="/reviews">
                Open Review Center <ArrowRight aria-hidden />
              </Link>
            </Button>
          </div>
        }
      />

      <dl
        aria-label="Summary"
        className="grid divide-y divide-border overflow-hidden rounded-lg border border-border bg-surface sm:grid-cols-[1.4fr_1fr_1fr_1fr] sm:divide-x sm:divide-y-0"
      >
        <Figure
          primary
          label="Waiting for review"
          value={formatInt(shownPendingCount)}
          loading={summary.isLoading && !demoMode}
          href="/reviews"
          hint={
            demoMode && pendingDemoCount
              ? `${formatInt(summary.data?.pending ?? 0)} API · ${formatInt(pendingDemoCount)} demo`
              : "Proposals from every stage"
          }
        />
        <Figure
          label="Datasets"
          value={formatInt(shownDatasetsCount)}
          loading={datasets.isLoading && !demoMode}
          href="/quality"
          hint={liveDatasetsCount > 0 ? "From platform database" : demoMode ? "Harbour Mutual workspace" : "No datasets yet"}
        />
        <Figure
          label="Audit entries"
          value={formatInt(shownAuditCount)}
          loading={audit.isLoading && !demoMode}
          href="/audit"
          hint="Append-only, hash-chained"
        />
        <Figure
          label="Services"
          value={<StatusBadge tone={healthTone} label={healthLabel} />}
          loading={health.isLoading}
          href="/settings"
          hint="Database, storage, queue"
        />
      </dl>

      {demoMode ? (
        <section aria-labelledby="datasets-heading">
          <SectionHead
            id="datasets-heading"
            title="Datasets · Harbour Mutual workspace"
            link={{ href: "/quality", label: "Assess quality" }}
          />
          <div className="overflow-x-auto rounded-lg border border-border bg-surface">
            <table className="w-full border-collapse text-small">
              <thead>
                <tr className="border-b border-border bg-surface-2 text-left text-caption font-medium text-muted-foreground">
                  <th scope="col" className="px-4 py-2.5">Dataset</th>
                  <th scope="col" className="px-4 py-2.5">Layer</th>
                  <th scope="col" className="px-4 py-2.5 text-right">Rows</th>
                  <th scope="col" className="px-4 py-2.5 text-right">Quality</th>
                  <th scope="col" className="px-4 py-2.5">Current stage</th>
                  <th scope="col" className="px-4 py-2.5">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {demoDatasets.map((d) => {
                  const stageId = datasetStages[d.id] ?? "quality";
                  const stage = STAGE_TABS.find((t) => t.id === stageId);
                  const isActive = d.id === activeDataset.id;
                  return (
                    <tr
                      key={d.id}
                      className={cn(
                        "cursor-pointer transition-colors hover:bg-hover",
                        layerRule(d.layer),
                        isActive && "bg-brand-soft/40",
                      )}
                      onClick={() => {
                        setActiveDatasetId(d.id);
                        router.push(stage?.href ?? "/quality");
                      }}
                    >
                      <td className="px-4 py-2.5">
                        <p className="font-medium text-foreground">{d.name}</p>
                        <p className="font-mono text-caption text-muted-foreground">{d.table}</p>
                      </td>
                      <td className="px-4 py-2.5">
                        <LayerChip layer={d.layer} version={d.version} />
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono tabular">{formatInt(d.rows)}</td>
                      <td className="px-4 py-2.5 text-right font-mono tabular">
                        {d.qualityScore !== null ? `${formatNumber(d.qualityScore, 1)} / 100` : "—"}
                      </td>
                      <td className="px-4 py-2.5">
                        <Link
                          href={stage?.href ?? "/quality"}
                          onClick={(e) => {
                            e.stopPropagation();
                            setActiveDatasetId(d.id);
                          }}
                          className="font-medium text-brand hover:underline"
                        >
                          {stage ? `${stage.stage}. ${stage.label}` : stageId}
                        </Link>
                      </td>
                      <td className="px-4 py-2.5 text-caption text-muted-foreground">
                        <Time relative value={d.updatedAt} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      <div className="grid gap-8 lg:grid-cols-[1.2fr_1fr]">
        <section aria-labelledby="attention">
          <SectionHead id="attention" title="Needs your attention" link={{ href: "/reviews", label: "All reviews" }} />
          {pending.isError && !demoMode ? (
            <ErrorState title="Reviews could not be loaded" error={pending.error} onRetry={() => pending.refetch()} />
          ) : pending.isLoading && !demoMode ? (
            <ListSkeleton rows={3} />
          ) : pending.data?.items.length ? (
            <ul className="divide-y divide-border">
              {pending.data.items.slice(0, 6).map((i) => (
                <li key={i.id} className="flex items-center gap-3 py-2.5">
                  <GateBadge gate={i.gate} />
                  <Link href="/reviews" className="min-w-0 flex-1 truncate hover:underline">
                    {i.title}
                  </Link>
                  <ReviewStatusBadge status={i.status} />
                </li>
              ))}
            </ul>
          ) : demoMode && pendingDemoItems.length ? (
            <ul className="divide-y divide-border">
              {pendingDemoItems.slice(0, 6).map((i) => (
                <li key={i.id} className="flex items-center gap-3 py-2.5">
                  <GateBadge gate={i.gate} />
                  <Link href="/reviews" className="min-w-0 flex-1 truncate hover:underline">
                    {i.title}
                  </Link>
                  <ReviewStatusBadge status={i.status} />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={ClipboardCheck}
              title="Nothing waiting"
              description="When a stage proposes a change, it appears here and in the Review Center."
            />
          )}
        </section>

        <section aria-labelledby="recent">
          <SectionHead id="recent" title="Recent activity" link={{ href: "/audit", label: "Audit log" }} />
          {audit.isError && !demoMode ? (
            <ErrorState title="Activity could not be loaded" error={audit.error} onRetry={() => audit.refetch()} />
          ) : audit.isLoading && !demoMode ? (
            <ListSkeleton rows={3} />
          ) : audit.data?.items.length ? (
            <ul className="divide-y divide-border">
              {audit.data.items.slice(0, 6).map((e) => (
                <li key={e.id} className="grid grid-cols-[auto_1fr_auto] items-baseline gap-3 py-2.5">
                  <span className="font-medium whitespace-nowrap">{e.actor}</span>
                  <span className="min-w-0 truncate text-muted-foreground">
                    {e.action.replace("review.", "").replace("_", "-")} ·{" "}
                    {String((e.details as Record<string, unknown>).title ?? e.entity_type)}
                  </span>
                  <Time relative value={e.occurred_at} className="text-caption whitespace-nowrap text-muted-foreground" />
                </li>
              ))}
            </ul>
          ) : demoMode && demoAudit.length ? (
            <ul className="divide-y divide-border">
              {demoAudit.slice(0, 6).map((e) => (
                <li key={e.id} className="grid grid-cols-[auto_1fr_auto] items-baseline gap-3 py-2.5">
                  <span className="font-medium whitespace-nowrap">{e.actor}</span>
                  <span className="min-w-0 truncate text-muted-foreground">
                    {e.action} · {e.subject}
                  </span>
                  <Time relative value={e.at} className="text-caption whitespace-nowrap text-muted-foreground" />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState icon={Activity} title="No activity yet" description="Every decision and change will be recorded here." />
          )}
        </section>
      </div>

      <section aria-labelledby="path">
        <SectionHead id="path" title="The path" />
        <ol className="grid gap-x-8 sm:grid-cols-2">
          {STAGE_TABS.map((t) => (
            <li key={t.id} className="border-b border-border">
              <Link href={t.href} className="grid grid-cols-[2rem_1fr_auto] items-baseline gap-2 px-1 py-2 hover:bg-hover">
                <span className="font-mono text-data text-muted-foreground tabular">{String(t.stage).padStart(2, "0")}</span>
                <span className={cn(t.status === "planned" && "text-muted-foreground")}>
                  {t.label}
                  <span className="ml-2 font-mono text-caption text-muted-foreground">{t.gates[0]}</span>
                </span>
                <span className="text-caption text-muted-foreground">
                  {t.status === "planned" ? `Planned · phase ${t.phase}` : "Ready"}
                </span>
              </Link>
            </li>
          ))}
        </ol>
        <p className="mt-4 max-w-3xl text-small text-muted-foreground">
          AI and rules propose; a person or a fixed rule approves. Raw data is never changed: each cleaning run makes a
          new Silver version. Reports, dashboards and chat read only analysis-ready Gold tables.
        </p>
      </section>
    </div>
  );
}
