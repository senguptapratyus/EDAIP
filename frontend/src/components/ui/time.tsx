"use client";

import { formatDateTime, formatRelative } from "@/lib/format";
import { useHydrated } from "@/lib/use-hydrated";

/**
 * A point in time, formatted in the reader's time zone. The server does not know that zone, so
 * until hydration this shows the date in UTC (ISO, minute precision); the browser then fills in
 * the local value. The full timestamp is always in the title and the dateTime attribute.
 */
export function Time({ value, relative = false, className }: { value: string | null | undefined; relative?: boolean; className?: string }) {
  const hydrated = useHydrated();
  if (!value) return <span className={className}>—</span>;
  const text = !hydrated ? `${value.slice(0, 16).replace("T", " ")} UTC` : relative ? formatRelative(value) : formatDateTime(value);
  return (
    <time dateTime={value} title={hydrated ? formatDateTime(value) : value} className={className}>
      {text}
    </time>
  );
}
