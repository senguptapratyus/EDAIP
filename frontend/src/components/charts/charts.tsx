"use client";

import { BarChart3, Table2 } from "lucide-react";
import { useReducedMotion } from "motion/react";
import { type ReactNode, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  type TooltipContentProps,
  type TooltipValueType,
  XAxis,
  YAxis,
} from "recharts";

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Time } from "@/components/ui/time";
import { APP_LOCALE } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/** Categorical series colours, assigned in this fixed order and never cycled (CVD-validated). */
export const SERIES = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"];

const AXIS = { fontSize: 12, fill: "var(--chart-axis)", fontFamily: "var(--font-code)" };
const numberFmt = new Intl.NumberFormat(APP_LOCALE);

/**
 * Frame for every chart: title, unit, time of the last refresh, and a chart/table switch so each
 * chart has a table view. One chart style across the product.
 */
export function ChartCard({
  title,
  description,
  unit,
  updatedAt,
  note,
  chart,
  table,
  className,
}: {
  title: string;
  description?: string;
  /** Unit of the values, e.g. "score out of 100" or "rows". */
  unit?: string;
  /** ISO time the data was last refreshed. */
  updatedAt?: string;
  note?: string;
  chart: ReactNode;
  table: ReactNode;
  className?: string;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  return (
    <section className={cn("rounded-lg border border-border bg-surface p-5", className)} aria-label={title}>
      <div className="mb-4 flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-subsection">{title}</h3>
          {description || unit ? (
            <p className="mt-0.5 text-small text-muted-foreground">
              {description}
              {description && unit ? " · " : ""}
              {unit ? <span>Unit: {unit}</span> : null}
            </p>
          ) : null}
        </div>
        <ToggleGroup
          type="single"
          size="sm"
          variant="outline"
          value={view}
          onValueChange={(v) => v && setView(v as "chart" | "table")}
          aria-label={`${title}: view as`}
        >
          <ToggleGroupItem value="chart" aria-label="Chart view">
            <BarChart3 aria-hidden />
          </ToggleGroupItem>
          <ToggleGroupItem value="table" aria-label="Table view">
            <Table2 aria-hidden />
          </ToggleGroupItem>
        </ToggleGroup>
      </div>
      {view === "chart" ? chart : table}
      {note || updatedAt ? (
        <p className="mt-4 text-caption text-muted-foreground">
          {note}
          {note && updatedAt ? " · " : ""}
          {updatedAt ? (
            <>
              Updated <Time value={updatedAt} />
            </>
          ) : null}
        </p>
      ) : null}
    </section>
  );
}

function ChartTooltip({ active, payload, label }: TooltipContentProps<TooltipValueType, string | number>) {
  if (!active || !payload?.length) return null;
  return (
    <div className="min-w-36 rounded-md border border-border bg-popover px-3 py-2 text-caption shadow-popover">
      <p className="mb-1.5 font-medium text-foreground">{label}</p>
      <ul className="space-y-1">
        {payload.map((p) => (
          <li key={String(p.dataKey)} className="flex items-center gap-2">
            <span aria-hidden className="size-2 rounded-full" style={{ background: p.color }} />
            <span className="text-muted-foreground">{p.name}</span>
            <span className="ml-auto font-mono font-medium text-foreground tabular">{numberFmt.format(Number(p.value))}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-caption text-muted-foreground" aria-label="Legend">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span aria-hidden className="h-0.5 w-3.5 rounded-full" style={{ background: i.color }} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

/** Single-series horizontal bars with the value written at the end of each bar. */
export function HBarChart({ data, name }: { data: { label: string; value: number }[]; name: string }) {
  const reduce = useReducedMotion();
  const height = Math.max(160, data.length * 40);
  return (
    <div style={{ height }} className="tabular">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 48, bottom: 0, left: 0 }} barCategoryGap={10}>
          <CartesianGrid horizontal={false} stroke="var(--chart-grid)" />
          <XAxis type="number" tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
          <YAxis type="category" dataKey="label" tick={AXIS} axisLine={false} tickLine={false} width={104} />
          <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ fill: "var(--hover)", opacity: 0.6 }} />
          <Bar dataKey="value" name={name} fill="var(--chart-1)" radius={[0, 4, 4, 0]} maxBarSize={16} isAnimationActive={!reduce} animationDuration={300}>
            <LabelList dataKey="value" position="right" offset={8} fill="var(--foreground)" fontSize={12} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Multi-series lines with a crosshair tooltip; legend always shown for 2+ series. */
export function MultiLineChart<K extends string>({
  data,
  xKey,
  series,
}: {
  data: Array<Record<string, string | number>>;
  xKey: string;
  series: { key: K; label: string }[];
}) {
  const reduce = useReducedMotion();
  return (
    <div>
      <Legend items={series.map((s, i) => ({ label: s.label, color: SERIES[i] }))} />
      <div className="h-64 tabular">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
            <XAxis dataKey={xKey} tick={AXIS} axisLine={false} tickLine={false} />
            <YAxis tick={AXIS} axisLine={false} tickLine={false} width={44} />
            <Tooltip content={(p) => <ChartTooltip {...p} />} cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }} />
            {series.map((s, i) => (
              <Line
                key={s.key}
                type="monotone"
                dataKey={s.key}
                name={s.label}
                stroke={SERIES[i]}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }}
                isAnimationActive={!reduce}
                animationDuration={300}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/**
 * One series over time with an optional target line. Single series: no legend; the card title
 * names it. The last point is labelled directly.
 */
export function TrendLine({
  data,
  xKey,
  yKey,
  name,
  target,
  domain = ["auto", "auto"],
  formatX,
  height = 200,
}: {
  data: Array<Record<string, string | number>>;
  xKey: string;
  yKey: string;
  name: string;
  target?: { value: number; label: string };
  domain?: [number | "auto", number | "auto"];
  formatX?: (v: string) => string;
  height?: number;
}) {
  const reduce = useReducedMotion();
  const last = data[data.length - 1];
  return (
    <div style={{ height }} className="tabular">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 12, right: 40, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--chart-grid)" />
          <XAxis dataKey={xKey} tick={AXIS} axisLine={false} tickLine={false} tickFormatter={formatX} minTickGap={16} />
          <YAxis tick={AXIS} axisLine={false} tickLine={false} width={36} domain={domain} />
          <Tooltip
            content={(p) => <ChartTooltip {...p} label={formatX && p.label ? formatX(String(p.label)) : p.label} />}
            cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }}
          />
          {target ? (
            <ReferenceLine
              y={target.value}
              stroke="var(--muted-foreground)"
              strokeDasharray="4 4"
              label={{ value: target.label, position: "insideTopLeft", fill: "var(--muted-foreground)", fontSize: 11 }}
            />
          ) : null}
          <Line
            type="monotone"
            dataKey={yKey}
            name={name}
            stroke="var(--chart-1)"
            strokeWidth={2}
            dot={{ r: 2.5, fill: "var(--chart-1)", strokeWidth: 0 }}
            activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }}
            isAnimationActive={!reduce}
            animationDuration={300}
          >
            <LabelList
              dataKey={yKey}
              content={(props) => {
                const { x, y, index } = props as { x?: number; y?: number; index?: number };
                if (index !== data.length - 1 || x === undefined || y === undefined || !last) return null;
                return (
                  <text x={Number(x) + 8} y={Number(y) + 4} fontSize={12} fill="var(--foreground)" fontFamily="var(--font-code)">
                    {String(last[yKey])}
                  </text>
                );
              }}
            />
          </Line>
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SimpleTable({ headers, rows }: { headers: string[]; rows: (string | number)[][] }) {
  return (
    <div className="overflow-auto rounded-md border border-border">
      <table className="w-full text-small">
        <thead>
          <tr>
            {headers.map((h, i) => (
              <th key={h} scope="col" className={cn("border-b border-border px-3 py-2 text-left text-caption font-medium text-muted-foreground", i > 0 && "text-right")}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={String(r[0])}>
              {r.map((c, i) => (
                <td key={i} className={cn("border-b border-border/60 px-3 py-2", i > 0 && "text-right font-mono tabular")}>
                  {typeof c === "number" ? numberFmt.format(c) : c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
