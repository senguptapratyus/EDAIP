"use client";

import { useMemo } from "react";

import { DataTable, type TableColumn } from "@/components/data/data-table";
import { formatInt } from "@/lib/format";

type Row = Record<string, unknown>;

function display(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

export function AffectedRowsTable({ rows, total, height = 280 }: { rows: unknown[]; total: number; height?: number }) {
  const data = rows.filter((r): r is Row => typeof r === "object" && r !== null);
  const columns = useMemo<TableColumn<Row>[]>(() => {
    const keys = Array.from(new Set(data.flatMap((r) => Object.keys(r))));
    return keys.map((k) => ({
      id: k,
      header: k,
      accessorFn: (r: Row) => r[k],
      cell: (c) => {
        const v = c.getValue();
        if (k === "before") return <span className="text-muted-foreground line-through decoration-muted-foreground/50">{display(v)}</span>;
        if (k === "after") return <span className="font-medium">{display(v)}</span>;
        return display(v);
      },
      meta: { numeric: data.every((r) => typeof r[k] === "number") },
    }));
  }, [data]);

  return (
    <DataTable
      columns={columns}
      data={data}
      height={height}
      density="compact"
      caption="Affected rows"
      toolbar={
        total > data.length
          ? `Showing the first ${formatInt(data.length)} of ${formatInt(total)} affected rows`
          : `${formatInt(total || data.length)} affected row(s)`
      }
    />
  );
}
