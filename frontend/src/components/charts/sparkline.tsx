import { formatInt } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * A tiny trend line for table cells: no axes, a dot on the latest value. The accessible name
 * states first, last and direction, so the cell makes sense without seeing the line.
 */
export function Sparkline({
  values,
  label,
  width = 88,
  height = 24,
  className,
}: {
  values: number[];
  /** What is measured, e.g. "Failed rows, last 8 runs". */
  label: string;
  width?: number;
  height?: number;
  className?: string;
}) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pad = 3;
  const x = (i: number) => pad + (i * (width - pad * 2)) / (values.length - 1);
  const y = (v: number) => height - pad - ((v - min) / span) * (height - pad * 2);
  const d = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
  const first = values[0];
  const last = values[values.length - 1];
  const direction = last < first ? "down" : last > first ? "up" : "flat";
  const lastX = x(values.length - 1);
  const lastY = y(last);
  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={`${label}: ${direction}, from ${formatInt(first)} to ${formatInt(last)}`}
      className={cn("overflow-visible", className)}
    >
      <path d={d} fill="none" stroke="var(--chart-1)" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={lastX} cy={lastY} r={2.5} fill="var(--chart-1)" stroke="var(--surface)" strokeWidth={1.5} />
    </svg>
  );
}
