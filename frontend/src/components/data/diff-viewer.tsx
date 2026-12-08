"use client";

import { ArrowRight } from "lucide-react";

import { formatInt } from "@/lib/format";
import { cn } from "@/lib/utils";

export interface DiffSummary {
  changedRows: number;
  changedCells: number;
  totalRows: number;
}

function cell<T extends object>(row: T, key: keyof T): string {
  const v = row[key];
  return v === null || v === undefined ? "" : String(v);
}

export function summariseDiff<T extends object>(before: T[], after: T[], columns: (keyof T)[]): DiffSummary {
  let changedRows = 0;
  let changedCells = 0;
  before.forEach((b, i) => {
    const a = after[i];
    const n = columns.filter((c) => cell(b, c) !== (a ? cell(a, c) : "")).length;
    if (n) changedRows++;
    changedCells += n;
  });
  return { changedRows, changedCells, totalRows: before.length };
}

/** Make invisible differences visible: leading/trailing/double spaces become a middle dot. */
function showSpaces(v: string) {
  return v.replace(/^ +| +$| {2,}/g, (m) => "·".repeat(m.length));
}

/**
 * Before/after view of a sample of rows. Changed cells get a soft ochre background that fades in
 * once, the new value in ink and the old value struck through beneath it. Unchanged rows stay
 * plain so the eye goes straight to what changes. Whitespace changes are shown as dots.
 */
export function DiffViewer<T extends object>({
  before,
  after,
  columns,
  keyColumn,
  caption,
  className,
}: {
  before: T[];
  after: T[];
  columns: (keyof T & string)[];
  keyColumn: keyof T & string;
  caption?: string;
  className?: string;
}) {
  const summary = summariseDiff(before, after, columns);
  return (
    <figure className={cn("flex flex-col gap-2", className)}>
      <figcaption className="flex flex-wrap items-center justify-between gap-2 text-small text-muted-foreground">
        <span>
          {caption ? `${caption} · ` : ""}
          <span className="text-foreground">{formatInt(summary.changedRows)}</span> of {formatInt(summary.totalRows)} sample
          rows change, <span className="text-foreground">{formatInt(summary.changedCells)}</span> cells
        </span>
        <span className="inline-flex items-center gap-3 text-caption">
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-xs border border-warning/40 bg-diff-changed" /> Changed cell
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="text-muted-foreground line-through">old</span>
            <ArrowRight aria-hidden className="size-3" /> new
          </span>
        </span>
      </figcaption>
      <div className="overflow-x-auto rounded-md border border-border bg-surface">
        <table className="w-full border-collapse text-small whitespace-nowrap">
          <thead>
            <tr className="bg-surface-2 text-left">
              {columns.map((c) => (
                <th key={c} scope="col" className="border-b border-border px-3 py-2 font-mono text-caption font-medium text-muted-foreground">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {before.map((b, i) => {
              const a = after[i] ?? b;
              return (
                <tr key={cell(b, keyColumn)} className="border-b border-border last:border-b-0 align-top">
                  {columns.map((c) => {
                    const oldV = cell(b, c);
                    const newV = cell(a, c);
                    const changed = oldV !== newV;
                    return (
                      <td
                        key={c}
                        className={cn("px-3 py-1.5 font-mono text-data", changed && "bg-diff-changed animate-settle")}
                      >
                        {changed ? (
                          <>
                            <span className="block text-foreground">{showSpaces(newV) || <em className="not-italic text-muted-foreground">empty</em>}</span>
                            <span className="block text-caption text-muted-foreground line-through decoration-muted-foreground/60">
                              <span className="sr-only">was </span>
                              {showSpaces(oldV) || "empty"}
                            </span>
                          </>
                        ) : (
                          <span className="text-foreground">{newV}</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
