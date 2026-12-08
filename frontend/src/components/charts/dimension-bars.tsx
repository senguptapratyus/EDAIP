"use client";

import { motion } from "motion/react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

export interface Dimension {
  id: string;
  label: string;
  score: number; // 0..100
  description?: string;
}

/**
 * Quality dimensions as thin horizontal bars on a 0–100 scale, labelled directly (name left,
 * value right), so no legend or axis is needed. Bars grow into place once on load. An optional
 * target tick shows the agreed minimum. Every bar has a tooltip with the exact value and meaning.
 */
export function DimensionBars({
  dimensions,
  target,
  className,
}: {
  dimensions: readonly Dimension[];
  target?: number;
  className?: string;
}) {
  return (
    <ul className={cn("flex flex-col gap-3", className)}>
      {dimensions.map((d, i) => {
        const below = target !== undefined && d.score < target;
        return (
          <li key={d.id}>
            <Tooltip>
              <TooltipTrigger asChild>
                <div
                  tabIndex={0}
                  className="grid grid-cols-[7.5rem_1fr_3rem] items-center gap-3 rounded-xs outline-offset-4"
                  aria-label={`${d.label}: ${formatNumber(d.score, 1)} out of 100${below ? ", below target" : ""}`}
                >
                  <span className="truncate text-small">{d.label}</span>
                  <span aria-hidden className="relative h-2 rounded-xs bg-surface-2">
                    <motion.span
                      className={cn("absolute inset-y-0 left-0 origin-left rounded-xs", below ? "bg-chart-2" : "bg-chart-1")}
                      style={{ width: `${d.score}%` }}
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: 1 }}
                      transition={{ duration: 0.3, delay: i * 0.03, ease: [0.2, 0, 0, 1] }}
                    />
                    {target !== undefined ? (
                      <span
                        className="absolute -top-1 -bottom-1 w-px bg-foreground/60"
                        style={{ left: `${target}%` }}
                      />
                    ) : null}
                  </span>
                  <span className="text-right font-mono text-data tabular">{formatNumber(d.score, 1)}</span>
                </div>
              </TooltipTrigger>
              <TooltipContent side="top" align="start">
                <span className="font-medium">{d.label}</span> {formatNumber(d.score, 1)} / 100
                {below ? ` · below target ${target}` : ""}
                {d.description ? <span className="block opacity-80">{d.description}</span> : null}
              </TooltipContent>
            </Tooltip>
          </li>
        );
      })}
      {target !== undefined ? (
        <li className="grid grid-cols-[7.5rem_1fr_3rem] gap-3 text-caption text-muted-foreground">
          <span />
          <span className="relative h-4">
            <span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: `${target}%` }}>
              Target {target}
            </span>
          </span>
          <span />
        </li>
      ) : null}
    </ul>
  );
}
