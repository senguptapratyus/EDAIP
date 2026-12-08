import { ArrowRight, CalendarClock, CircleCheckBig, ClipboardCheck } from "lucide-react";
import Link from "next/link";

import { PageHeader } from "@/components/feedback/states";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { tabById } from "@/lib/nav";

/** Shown for tabs whose feature is not built yet: says what is coming, when, and what to do now. */
export function PlannedPage({ id }: { id: string }) {
  const tab = tabById(id);
  return (
    <>
      <PageHeader
        icon={tab.icon}
        title={tab.label}
        description={tab.description}
        meta={<StatusBadge tone="neutral" icon={CalendarClock} label={`Planned · phase ${tab.phase}`} />}
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <section className="rounded-xl border border-border bg-surface p-6 shadow-soft">
          <h2 className="text-sm font-semibold">What this page will do</h2>
          <ul className="mt-4 space-y-3">
            {tab.plannedFeatures?.map((f) => (
              <li key={f} className="flex gap-3 text-sm">
                <CircleCheckBig aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
                <span>{f}</span>
              </li>
            ))}
          </ul>
        </section>
        <aside className="space-y-4">
          <section className="rounded-xl border border-dashed border-border p-6">
            <h2 className="text-sm font-semibold">Human review</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {tab.gates.length
                ? `Proposals from this stage will go to the Review Center under gate ${tab.gates.join(", ")}. Nothing is applied until a person or a fixed rule approves it.`
                : "This stage does not change data, so it has no review gate of its own."}
            </p>
            <Button variant="outline" size="sm" className="mt-4" asChild>
              <Link href="/reviews">
                <ClipboardCheck aria-hidden /> Open Review Center <ArrowRight aria-hidden />
              </Link>
            </Button>
          </section>
          <p className="px-1 text-xs text-muted-foreground">
            This tab is part of delivery phase {tab.phase}. Each phase ships with tests and a short summary before the next starts.
          </p>
        </aside>
      </div>
    </>
  );
}
