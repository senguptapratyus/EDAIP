"use client";

import {
  type ColumnDef,
  createSortedRowModel,
  flexRender,
  metaHelper,
  type RowData,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  sortFn_datetime,
  sortFn_text,
  tableFeatures,
  useTable,
} from "@tanstack/react-table";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowDown, ArrowUp, ArrowUpDown, Rows2, Rows3 } from "lucide-react";
import { type ReactNode, useRef, useState } from "react";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";

export type Density = "comfortable" | "compact";

/** Table features used across EDAIP (TanStack Table v9 registers features explicitly). */
const features = tableFeatures({
  rowSortingFeature,
  sortedRowModel: createSortedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric, basic: sortFn_basic, datetime: sortFn_datetime, text: sortFn_text },
  columnMeta: metaHelper<{ numeric?: boolean }>(),
});

/** Column definition for {@link DataTable}. `meta.numeric` right-aligns with tabular figures. */
export type TableColumn<T extends RowData> = ColumnDef<typeof features, T, unknown>;
/** Must match --row-height in tokens.css (the virtualiser needs a number). */
const ROW_HEIGHT: Record<Density, number> = { comfortable: 40, compact: 32 };

export function DensityToggle({ value, onChange }: { value: Density; onChange: (d: Density) => void }) {
  return (
    <ToggleGroup
      type="single"
      value={value}
      onValueChange={(v) => v && onChange(v as Density)}
      variant="outline"
      size="sm"
      aria-label="Row density"
    >
      <ToggleGroupItem value="comfortable" aria-label="Comfortable rows">
        <Rows2 aria-hidden />
        <span className="hidden sm:inline">Comfortable</span>
      </ToggleGroupItem>
      <ToggleGroupItem value="compact" aria-label="Compact rows">
        <Rows3 aria-hidden />
        <span className="hidden sm:inline">Compact</span>
      </ToggleGroupItem>
    </ToggleGroup>
  );
}

/**
 * Table for large data: only the visible rows are rendered (virtualised), header stays put,
 * columns sort on click or Enter. `numeric` in column meta right-aligns with tabular figures.
 */
export function DataTable<T extends RowData>({
  columns,
  data,
  height = 480,
  density: controlledDensity,
  onRowClick,
  rowLabel,
  empty,
  caption,
  toolbar,
}: {
  columns: TableColumn<T>[];
  data: T[];
  height?: number;
  density?: Density;
  onRowClick?: (row: T) => void;
  rowLabel?: (row: T) => string;
  empty?: ReactNode;
  caption?: string;
  toolbar?: ReactNode;
}) {
  const [localDensity, setLocalDensity] = useState<Density>("comfortable");
  const density = controlledDensity ?? localDensity;
  const table = useTable({ features, columns, data });
  const rows = table.getRowModel().rows;
  const scrollRef = useRef<HTMLDivElement>(null);
  // TanStack Virtual returns non-memoisable functions by design; the React Compiler lint rule
  // flags that, but this component re-renders on scroll exactly as intended.
  // eslint-disable-next-line react-hooks/incompatible-library
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => ROW_HEIGHT[density],
    initialRect: { width: 800, height },
    overscan: 12,
  });
  const items = virtualizer.getVirtualItems();
  const renderedRows = items.length ? items.map((vi) => rows[vi.index]) : rows.slice(0, 20);
  const padTop = items.length ? items[0].start : 0;
  const padBottom = items.length ? virtualizer.getTotalSize() - items[items.length - 1].end : 0;
  const colCount = table.getAllLeafColumns().length;

  return (
    <div data-density={density} className="overflow-hidden rounded-lg border border-border bg-surface">
      {toolbar !== undefined || controlledDensity === undefined ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-2.5">
          <div className="text-body text-muted-foreground">{toolbar}</div>
          {controlledDensity === undefined ? <DensityToggle value={density} onChange={setLocalDensity} /> : null}
        </div>
      ) : null}
      <div ref={scrollRef} style={{ maxHeight: height }} className="overflow-auto" tabIndex={rows.length ? 0 : -1}
        role="region" aria-label={caption ?? "Table"}>
        <table className="w-full border-separate border-spacing-0 text-small">
          {caption ? <caption className="sr-only">{caption}</caption> : null}
          <thead className="sticky top-0 z-(--z-sticky) bg-surface-2">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => {
                  const sorted = header.column.getIsSorted();
                  const numeric = header.column.columnDef.meta?.numeric;
                  const canSort = header.column.getCanSort();
                  return (
                    <th
                      key={header.id}
                      scope="col"
                      aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined}
                      className={cn(
                        "border-b border-border px-(--cell-px) py-2 text-left text-caption font-medium whitespace-nowrap text-muted-foreground",
                        numeric && "text-right",
                      )}
                    >
                      {header.isPlaceholder ? null : canSort ? (
                        <button
                          type="button"
                          onClick={header.column.getToggleSortingHandler()}
                          className={cn("inline-flex items-center gap-1 rounded-xs hover:text-foreground", numeric && "flex-row-reverse")}
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {sorted === "asc" ? (
                            <ArrowUp aria-hidden className="size-3" />
                          ) : sorted === "desc" ? (
                            <ArrowDown aria-hidden className="size-3" />
                          ) : (
                            <ArrowUpDown aria-hidden className="size-3 opacity-40" />
                          )}
                        </button>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={colCount} className="px-4 py-10 text-center text-body text-muted-foreground">
                  {empty ?? "No rows to show."}
                </td>
              </tr>
            ) : null}
            {padTop > 0 ? (
              <tr aria-hidden>
                <td colSpan={colCount} style={{ height: padTop }} />
              </tr>
            ) : null}
            {renderedRows.map((row) => {
              const clickable = Boolean(onRowClick);
              return (
                <tr
                  key={row.id}
                  style={{ height: ROW_HEIGHT[density] }}
                  className={cn("group", clickable && "cursor-pointer")}
                  onClick={clickable ? () => onRowClick?.(row.original) : undefined}
                  onKeyDown={
                    clickable
                      ? (e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            onRowClick?.(row.original);
                          }
                        }
                      : undefined
                  }
                  tabIndex={clickable ? 0 : undefined}
                  aria-label={clickable && rowLabel ? rowLabel(row.original) : undefined}
                >
                  {row.getAllCells().map((cell) => {
                    const numeric = cell.column.columnDef.meta?.numeric;
                    return (
                      <td
                        key={cell.id}
                        className={cn(
                          "border-b border-border px-(--cell-px) whitespace-nowrap group-last:border-b-0",
                          clickable && "group-hover:bg-hover group-focus-visible:bg-hover",
                          numeric && "text-right font-mono tabular",
                        )}
                      >
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            {padBottom > 0 ? (
              <tr aria-hidden>
                <td colSpan={colCount} style={{ height: padBottom }} />
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
