"use client";

import { Clock3, UserRound } from "lucide-react";

import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { GateBadge, ReviewStatusBadge, RiskBadge } from "@/components/status/status-badge";
import { Time } from "@/components/ui/time";
import type { ReviewItem, SystemInfo } from "@/lib/api/client";

import { AffectedRowsTable } from "./affected-rows";
import { DecisionPanel } from "./decision-panel";

export function thresholdFor(item: ReviewItem, info?: SystemInfo): number | undefined {
  const t = info?.thresholds as { mapping?: { auto_approve?: number }; ocr?: { auto_approve?: number } } | undefined;
  if (item.gate === "G6") return t?.mapping?.auto_approve;
  if (item.gate === "G3") return t?.ocr?.auto_approve;
  return undefined;
}

function Payload({ payload }: { payload: Record<string, unknown> }) {
  const entries = Object.entries(payload);
  if (!entries.length) return null;
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
      {entries.map(([k, v]) => (
        <div key={k} className="min-w-0">
          <dt className="text-caption text-muted-foreground">{k.replaceAll("_", " ")}</dt>
          <dd className="mt-0.5 text-body break-words">
            {typeof v === "object" && v !== null ? (
              <pre className="overflow-auto rounded-md bg-surface-2 px-2 py-1.5 font-mono text-caption">{JSON.stringify(v, null, 2)}</pre>
            ) : typeof v === "boolean" ? (
              v ? "Yes" : "No"
            ) : (
              String(v)
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export function ReviewDetail({ item, info }: { item: ReviewItem; info?: SystemInfo }) {
  const gate = info?.gates.find((g) => g.id === item.gate);
  const threshold = thresholdFor(item, info);
  const minChars =
    (info?.thresholds as { review?: { high_risk_reason_min_chars?: number } } | undefined)?.review
      ?.high_risk_reason_min_chars ?? 10;

  return (
    <article className="space-y-6" aria-labelledby={`review-${item.id}`}>
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <ReviewStatusBadge status={item.status} />
          <GateBadge gate={item.gate} name={gate?.name} />
          <RiskBadge risk={item.risk} />
        </div>
        <h2 id={`review-${item.id}`} className="text-section">
          {item.title}
        </h2>
        {item.summary ? <p className="text-body text-muted-foreground">{item.summary}</p> : null}
        <div className="flex flex-wrap gap-x-6 gap-y-2 text-caption text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <UserRound aria-hidden className="size-3.5" /> Proposed by {item.proposed_by}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Clock3 aria-hidden className="size-3.5" /> <Time value={item.created_at} />
          </span>
        </div>
      </div>

      {item.confidence !== null && item.confidence !== undefined ? (
        <div className="space-y-1.5">
          <p className="text-caption text-muted-foreground">
            Confidence{threshold !== undefined ? ` · auto-approve at ${threshold.toFixed(2)} (marker)` : ""}
          </p>
          <ConfidenceMeter value={item.confidence} threshold={threshold} />
        </div>
      ) : null}

      <Payload payload={item.payload} />

      {item.affected_rows.length ? (
        <div className="space-y-2">
          <h3 className="text-body font-semibold">Affected rows</h3>
          <AffectedRowsTable rows={item.affected_rows} total={item.affected_row_count} />
        </div>
      ) : null}

      {item.status === "pending" ? (
        <DecisionPanel key={item.id} item={item} minChars={minChars} />
      ) : (
        <div className="rounded-lg border border-border bg-surface-2/50 p-5 text-body">
          <p className="font-medium">
            {item.status === "auto_approved" ? "Approved by a fixed rule" : `Decided by ${item.decided_by ?? "—"}`}
          </p>
          <p className="mt-0.5 text-muted-foreground">
            <Time value={item.decided_at} />
            {item.decision_reason ? ` · ${item.decision_reason}` : ""}
          </p>
        </div>
      )}
    </article>
  );
}
