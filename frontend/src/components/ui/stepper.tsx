"use client";

import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";

export type StepStatus = "done" | "current" | "upcoming" | "skipped";

export interface Step {
  id: string;
  label: string;
  status: StepStatus;
  /** Short extra text for tooltips and screen readers, e.g. the gate. */
  hint?: string;
  href?: string;
}

const STATUS_TEXT: Record<StepStatus, string> = {
  done: "done",
  current: "current stage",
  upcoming: "not started",
  skipped: "skipped",
};

/**
 * A slim stage tracker: a ruled line with one mark per stage. Done marks are filled, the current
 * one is ringed, skipped ones are dashed. When a stage becomes done its mark fills and a small
 * dot of "data" travels once along the line to the next stage. No looping animation.
 *
 * `labels="all"` prints every label (wide pages); `labels="current"` prints only the current one
 * (top bar). Screen readers always get the full list with each stage's status.
 */
export function Stepper({
  steps,
  labels = "all",
  className,
  "aria-label": ariaLabel = "Stages",
}: {
  steps: Step[];
  labels?: "all" | "current";
  className?: string;
  "aria-label"?: string;
}) {
  const reduce = useReducedMotion();
  const previous = useRef<Record<string, StepStatus> | null>(null);
  const [travelFrom, setTravelFrom] = useState<string | null>(null);

  useEffect(() => {
    const prev = previous.current;
    if (prev) {
      const justDone = steps.find((s) => s.status === "done" && prev[s.id] && prev[s.id] !== "done");
      if (justDone && !reduce) setTravelFrom(justDone.id);
    }
    previous.current = Object.fromEntries(steps.map((s) => [s.id, s.status]));
  }, [steps, reduce]);

  return (
    <ol aria-label={ariaLabel} className={cn("flex w-full items-start", className)}>
      {steps.map((step, i) => {
        const last = i === steps.length - 1;
        const showLabel = labels === "all" || step.status === "current";
        const labelClass = cn(
          "mt-1.5 pr-2 text-caption leading-tight hyphens-auto break-words",
          step.status === "current" ? "font-medium text-foreground" : "text-muted-foreground",
          !showLabel && "sr-only",
        );
        const labelContent = (
          <>
            {step.label}
            <span className="sr-only">
              {", "}
              {STATUS_TEXT[step.status]}
              {step.hint ? `, ${step.hint}` : ""}
            </span>
          </>
        );
        return (
          <li
            key={step.id}
            aria-current={step.status === "current" ? "step" : undefined}
            className={cn("relative flex min-w-0 flex-1 flex-col", last && "flex-none")}
          >
            <div className="flex h-3 items-center">
              <Mark status={step.status} />
              {!last ? (
                <span aria-hidden className="relative mx-1 h-px flex-1 bg-border-strong">
                  <motion.span
                    className="absolute inset-0 origin-left bg-brand"
                    initial={false}
                    animate={{ scaleX: step.status === "done" ? 1 : 0 }}
                    transition={{ duration: 0.3, ease: [0.2, 0, 0, 1] }}
                  />
                  {travelFrom === step.id ? (
                    <motion.span
                      className="absolute top-1/2 size-1.5 -translate-y-1/2 rounded-full bg-brand"
                      initial={{ left: "0%", opacity: 1 }}
                      animate={{ left: "100%", opacity: 0 }}
                      transition={{ duration: 0.6, ease: [0.4, 0, 0.2, 1] }}
                      onAnimationComplete={() => setTravelFrom(null)}
                    />
                  ) : null}
                </span>
              ) : null}
            </div>
            {step.href ? (
              <Link href={step.href} title={step.hint} className={cn(labelClass, "hover:text-foreground hover:underline")}>
                {labelContent}
              </Link>
            ) : (
              <span title={step.hint} className={labelClass}>
                {labelContent}
              </span>
            )}
          </li>
        );
      })}
    </ol>
  );
}

function Mark({ status }: { status: StepStatus }) {
  return (
    <span
      aria-hidden
      className={cn(
        "relative size-2.5 shrink-0 rounded-full border transition-colors duration-300",
        status === "done" && "border-brand bg-brand",
        status === "current" && "border-brand bg-surface ring-2 ring-brand/25",
        status === "upcoming" && "border-border-strong bg-surface",
        status === "skipped" && "border-dashed border-muted-foreground bg-transparent",
      )}
    >
      {status === "current" ? <span className="absolute inset-0.5 rounded-full bg-brand" /> : null}
    </span>
  );
}
