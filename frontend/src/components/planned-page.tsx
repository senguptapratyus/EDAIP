import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { PageHeader } from "@/components/feedback/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Stepper } from "@/components/ui/stepper";
import type { TabId } from "@/lib/feature-flags";
import { nextStage, STAGE_TABS, tabById } from "@/lib/nav";

/** Shown for tabs whose feature is not built yet: says what is coming, when, and what to do now. */
export function PlannedPage({ id }: { id: TabId }) {
  const tab = tabById(id);
  const next = nextStage(id);
  return (
    <>
      <PageHeader
        eyebrow={tab.stage !== undefined ? `Stage ${tab.stage} of 10 · gate ${tab.gates[0]}` : undefined}
        title={tab.label}
        description={tab.description}
        meta={
          <Badge variant="outline" size="md">
            Planned · phase {tab.phase}
          </Badge>
        }
        actions={
          next ? (
            <Button variant="outline" asChild>
              <Link href={next.href}>
                Next: {next.label} <ArrowRight aria-hidden />
              </Link>
            </Button>
          ) : undefined
        }
      />
      {tab.stage !== undefined ? (
        <Stepper
          className="mb-8"
          aria-label="The ten stages"
          steps={STAGE_TABS.map((t) => ({
            id: t.id,
            label: t.label,
            hint: t.gates[0],
            href: t.href,
            status: t.id === id ? "current" : "upcoming",
          }))}
        />
      ) : null}
      <div className="grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <section aria-labelledby="will-do">
          <h2 id="will-do" className="border-b border-border-strong pb-2 text-section">
            What this page will do
          </h2>
          <ol className="divide-y divide-border">
            {tab.plannedFeatures?.map((f, i) => (
              <li key={f} className="grid grid-cols-[2rem_1fr] py-2.5">
                <span className="font-mono text-data text-muted-foreground tabular">{String(i + 1).padStart(2, "0")}</span>
                <span>{f}</span>
              </li>
            ))}
          </ol>
        </section>
        <aside aria-labelledby="review" className="h-fit rounded-lg border border-border bg-surface p-5">
          <h2 id="review" className="text-subsection">
            Human review
          </h2>
          <p className="mt-1 text-muted-foreground">
            {tab.gates.length
              ? `Proposals from this stage will go to the Review Center under gate ${tab.gates.join(", ")}. Nothing is applied until a person or a fixed rule approves it.`
              : "This page does not change data, so it has no review gate of its own."}
          </p>
          <Link href="/reviews" className="mt-3 inline-flex items-center gap-1 text-small text-brand hover:underline">
            Open Review Center <ArrowRight aria-hidden className="size-3.5" />
          </Link>
          <p className="mt-4 border-t border-border pt-3 text-caption text-muted-foreground">
            Built in delivery phase {tab.phase}. Each phase ships with tests and a short summary before the next starts.
          </p>
        </aside>
      </div>
    </>
  );
}
