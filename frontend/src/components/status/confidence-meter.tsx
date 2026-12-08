import { cn } from "@/lib/utils";

/**
 * Confidence 0..1 as a thin bar with the number beside it. The optional threshold tick shows
 * where the auto-approve rule sits, so a reviewer sees why an item was or wasn't auto-approved.
 */
export function ConfidenceMeter({
  value,
  threshold,
  className,
}: {
  value: number | null | undefined;
  threshold?: number;
  className?: string;
}) {
  if (value === null || value === undefined) {
    return <span className="text-body text-muted-foreground">No score</span>;
  }
  const pct = Math.max(0, Math.min(1, value)) * 100;
  const above = threshold !== undefined && value >= threshold;
  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div
        role="meter"
        aria-valuemin={0}
        aria-valuemax={1}
        aria-valuenow={value}
        aria-label={`Confidence ${value.toFixed(2)}${threshold !== undefined ? `, threshold ${threshold.toFixed(2)}` : ""}`}
        className="relative h-1.5 w-28 overflow-visible rounded-full bg-surface-2"
      >
        <div
          className={cn("h-full rounded-full", above ? "bg-primary" : "bg-muted-foreground/60")}
          style={{ width: `${pct}%` }}
        />
        {threshold !== undefined ? (
          <div
            aria-hidden
            className="absolute -top-1 h-3.5 w-0.5 rounded-full bg-foreground/70"
            style={{ left: `calc(${threshold * 100}% - 1px)` }}
          />
        ) : null}
      </div>
      <span className="text-body font-medium tabular">{value.toFixed(2)}</span>
    </div>
  );
}
