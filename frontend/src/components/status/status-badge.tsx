import {
  BadgeCheck,
  CircleAlert,
  CircleCheck,
  CircleDashed,
  CircleX,
  Clock3,
  Info,
  type LucideIcon,
  ShieldAlert,
  TriangleAlert,
} from "lucide-react";

import { cn } from "@/lib/utils";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral" | "accent";

const TONE_CLASSES: Record<Tone, string> = {
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info",
  neutral: "bg-surface-2 text-muted-foreground",
  accent: "bg-primary-soft text-primary",
};

const TONE_ICONS: Record<Tone, LucideIcon> = {
  success: CircleCheck,
  warning: TriangleAlert,
  danger: CircleAlert,
  info: Info,
  neutral: CircleDashed,
  accent: Info,
};

/**
 * A status pill. Always icon + text: colour is never the only signal (WCAG 1.4.1).
 */
export function StatusBadge({
  tone,
  label,
  icon,
  className,
}: {
  tone: Tone;
  label: string;
  icon?: LucideIcon;
  className?: string;
}) {
  const Icon = icon ?? TONE_ICONS[tone];
  return (
    <span
      className={cn(
        "inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium whitespace-nowrap",
        TONE_CLASSES[tone],
        className,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {label}
    </span>
  );
}

const REVIEW_STATUS: Record<string, { tone: Tone; label: string; icon: LucideIcon }> = {
  pending: { tone: "warning", label: "Pending", icon: Clock3 },
  approved: { tone: "success", label: "Approved", icon: CircleCheck },
  rejected: { tone: "danger", label: "Rejected", icon: CircleX },
  auto_approved: { tone: "info", label: "Auto-approved", icon: BadgeCheck },
  superseded: { tone: "neutral", label: "Superseded", icon: CircleDashed },
};

export function ReviewStatusBadge({ status }: { status: string }) {
  const s = REVIEW_STATUS[status] ?? { tone: "neutral" as Tone, label: status, icon: CircleDashed };
  return <StatusBadge tone={s.tone} label={s.label} icon={s.icon} />;
}

export function RiskBadge({ risk }: { risk: "low" | "high" }) {
  return risk === "high" ? (
    <StatusBadge tone="danger" label="High risk" icon={ShieldAlert} />
  ) : (
    <StatusBadge tone="neutral" label="Low risk" />
  );
}

export function GateBadge({ gate, name }: { gate: string; name?: string }) {
  return (
    <span
      className="inline-flex h-6 shrink-0 items-center gap-1 rounded-md border border-border bg-surface px-2 text-xs font-medium tabular text-muted-foreground"
      title={name ? `${gate}: ${name}` : gate}
    >
      <span className="text-foreground">{gate}</span>
      {name ? <span className="hidden sm:inline">· {name}</span> : null}
    </span>
  );
}
