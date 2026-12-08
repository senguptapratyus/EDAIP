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

import { Badge } from "@/components/ui/badge";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral" | "accent";

const TONE_VARIANT = {
  success: "success",
  warning: "warning",
  danger: "danger",
  info: "info",
  neutral: "neutral",
  accent: "brand",
} as const satisfies Record<Tone, string>;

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
    <Badge variant={TONE_VARIANT[tone]} size="md" className={className}>
      <Icon aria-hidden data-icon="inline-start" />
      {label}
    </Badge>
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
      className="inline-flex h-6 shrink-0 items-center gap-1 rounded-sm border border-border bg-surface px-1.5 font-mono text-caption text-muted-foreground"
      title={name ? `${gate}: ${name}` : gate}
    >
      <span className="text-foreground">{gate}</span>
      {name ? <span className="hidden sm:inline">· {name}</span> : null}
    </span>
  );
}
