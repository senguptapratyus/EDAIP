"use client";

import { animate, motion, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { useEffect } from "react";

import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";

const START = 230; // degrees from 12 o'clock; a 260° sweep leaves a symmetric gap at the bottom
const SWEEP = 260;

function polar(cx: number, cy: number, r: number, deg: number) {
  const rad = ((deg - 90) * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function arc(cx: number, cy: number, r: number, from: number, to: number) {
  const a = polar(cx, cy, r, from);
  const b = polar(cx, cy, r, to);
  const large = to - from > 180 ? 1 : 0;
  return `M ${a.x} ${a.y} A ${r} ${r} 0 ${large} 1 ${b.x} ${b.y}`;
}

/**
 * A quality score out of 100: an open arc in the accent colour, the number in the middle and the
 * change since the previous run below it. The arc and number count up once on load, then stay
 * still. With reduced motion they appear at their final value.
 */
export function ScoreGauge({
  value,
  previous,
  label = "Quality score",
  size = 168,
  className,
}: {
  value: number;
  previous?: number;
  label?: string;
  size?: number;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const clamped = Math.max(0, Math.min(100, value));
  // Start at 0 on server and client alike (hydration-safe); the effect jumps or counts up.
  const progress = useMotionValue(0);
  const shown = useTransform(progress, (v) => v.toFixed(1));
  const pathLength = useTransform(progress, (v) => v / 100);

  useEffect(() => {
    if (reduce) {
      progress.set(clamped);
      return;
    }
    const controls = animate(progress, clamped, { duration: 0.7, ease: [0.2, 0, 0, 1] });
    return () => controls.stop();
  }, [clamped, progress, reduce]);

  const c = size / 2;
  const stroke = Math.max(6, Math.round(size / 24));
  const r = c - stroke;
  const track = arc(c, c, r, START, START + SWEEP);
  const delta = previous === undefined ? undefined : clamped - previous;

  return (
    <figure className={cn("inline-flex flex-col items-center", className)}>
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          role="img"
          aria-label={`${label}: ${formatNumber(clamped, 1)} out of 100${
            delta !== undefined ? `, ${delta >= 0 ? "up" : "down"} ${formatNumber(Math.abs(delta), 1)} since the previous run` : ""
          }`}
        >
          <path d={track} fill="none" stroke="var(--surface-2)" strokeWidth={stroke} strokeLinecap="round" />
          <motion.path
            d={track}
            fill="none"
            stroke="var(--brand)"
            strokeWidth={stroke}
            strokeLinecap="round"
            style={{ pathLength }}
          />
        </svg>
        <div aria-hidden className="absolute inset-0 flex flex-col items-center justify-center pt-1">
          <motion.span className="font-mono text-figure tabular">{shown}</motion.span>
          <span className="text-caption text-muted-foreground">out of 100</span>
        </div>
      </div>
      <figcaption className="-mt-3 flex flex-col items-center gap-0.5">
        <span className="text-small font-medium">{label}</span>
        {delta !== undefined ? <Delta delta={delta} /> : null}
      </figcaption>
    </figure>
  );
}

function Delta({ delta }: { delta: number }) {
  const Icon = delta > 0.05 ? ArrowUpRight : delta < -0.05 ? ArrowDownRight : Minus;
  const text =
    Math.abs(delta) < 0.05
      ? "No change since last run"
      : `${delta > 0 ? "+" : "−"}${formatNumber(Math.abs(delta), 1)} since last run`;
  return (
    <span className="inline-flex items-center gap-1 text-caption text-muted-foreground">
      <Icon aria-hidden className="size-3.5" />
      <span className="tabular">{text}</span>
    </span>
  );
}
