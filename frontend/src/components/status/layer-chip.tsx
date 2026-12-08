"use client";

import { AnimatePresence, motion } from "motion/react";

import type { Layer } from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";

const LAYER = {
  bronze: { label: "Bronze", text: "text-bronze", mark: "bg-bronze-mark", rule: "border-l-bronze-mark",
    hint: "Raw data, exactly as it arrived. Never changed." },
  silver: { label: "Silver", text: "text-silver", mark: "bg-silver-mark", rule: "border-l-silver-mark",
    hint: "Validated and cleaned. Each cleaning run makes a new version." },
  gold: { label: "Gold", text: "text-gold", mark: "bg-gold-mark", rule: "border-l-gold-mark",
    hint: "Analysis-ready. Dashboards, reports and chat read only from Gold." },
} as const satisfies Record<Layer, unknown>;

export const LAYERS = LAYER;

/**
 * The medallion mark: a small dot plus the layer name (and version). Always the word too, never
 * colour alone. When the layer changes the chip cross-fades (fade only, no movement).
 */
export function LayerChip({
  layer,
  version,
  className,
}: {
  layer: Layer;
  version?: number;
  className?: string;
}) {
  const l = LAYER[layer];
  const text = version !== undefined ? `${l.label} v${version}` : l.label;
  return (
    <span
      className={cn(
        "relative inline-grid h-5 shrink-0 items-center rounded-xs border border-border bg-surface px-1.5 text-caption font-medium",
        className,
      )}
      title={l.hint}
    >
      <AnimatePresence initial={false} mode="popLayout">
        <motion.span
          key={text}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: [0.2, 0, 0, 1] }}
          className={cn("col-start-1 row-start-1 inline-flex items-center gap-1.5", l.text)}
        >
          <span aria-hidden className={cn("size-1.5 rounded-full", l.mark)} />
          <span className="whitespace-nowrap">{text}</span>
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

/** Classes for the 2px layer rule on the left edge of a dataset row or panel. */
export function layerRule(layer: Layer) {
  return cn("border-l-2", LAYER[layer].rule);
}
