import { cn } from "@/lib/utils";

/**
 * The EDAIP mark: three short rules in the medallion tones, stacked like ledger lines. Bronze at
 * the bottom (raw), gold on top (analysis-ready). Decorative; the wordmark next to it names it.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span aria-hidden className={cn("inline-flex size-8 flex-col justify-center gap-[3px] rounded-md border border-border-strong bg-surface px-[7px]", className)}>
      <span className="h-[3px] w-full rounded-full bg-gold-mark" />
      <span className="h-[3px] w-4/5 rounded-full bg-silver-mark" />
      <span className="h-[3px] w-3/5 rounded-full bg-bronze-mark" />
    </span>
  );
}
