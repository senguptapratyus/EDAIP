"use client";

import { Check, Download, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatInt } from "@/lib/format";
import { AUDIT_LOG, type AuditSample, REVIEW_QUEUE, type ReviewSample } from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";

import { Panel, Section, Specimen } from "./parts";

export function ControlsSection() {
  const [email, setEmail] = useState("priya.raman@harbour");
  const invalid = !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email);
  return (
    <Section
      id="controls"
      title="Controls and status"
      description="Primary buttons use ink background with paper text. Stamp colour is reserved for items waiting for a decision."
    >
      <Panel className="py-0">
        <Specimen label="Buttons" note="Primary is ink on paper">
          <div className="flex flex-wrap items-center gap-2">
            <Button>Load to warehouse</Button>
            <Button variant="outline">
              <Download aria-hidden /> Export CSV
            </Button>
            <Button variant="ghost">Cancel</Button>
            <Button variant="danger">
              <Trash2 aria-hidden /> Drop 52 rows
            </Button>
          </div>
        </Specimen>

        <Specimen label="Decision badges" note="Stamp, approved, held, rejected">
          <div className="flex flex-wrap items-center gap-3 text-caption">
            <span className="inline-flex items-center gap-1.5 rounded-sm bg-stamp-soft px-2 py-1 font-medium text-stamp">
              Needs decision
            </span>
            <span className="inline-flex h-5 items-center rounded-full bg-stamp px-2 font-mono font-medium text-stamp-ink tabular">
              5
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-sm bg-success-soft px-2 py-1 font-medium text-approved">
              <Check aria-hidden className="size-3.5" /> Approved
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-sm bg-warning-soft px-2 py-1 font-medium text-foreground">
              Held for review
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-sm bg-danger-soft px-2 py-1 font-medium text-rejected">
              <X aria-hidden className="size-3.5" /> Rejected
            </span>
          </div>
        </Specimen>

        <Specimen label="Input" note="Sentence-case label and inline validation">
          <div className="grid max-w-md gap-1.5">
            <Label htmlFor="ds-email">Reviewer email</Label>
            <Input
              id="ds-email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={invalid}
              aria-describedby="ds-email-msg"
            />
            <p id="ds-email-msg" className={invalid ? "text-caption text-rejected" : "text-caption text-muted-foreground"}>
              {invalid ? "Add the domain, e.g. priya.raman@harbour.example" : "Recorded with your approvals."}
            </p>
          </div>
        </Specimen>
      </Panel>
    </Section>
  );
}

export function ReviewSection() {
  const [queue, setQueue] = useState<(ReviewSample & { state?: "approved" | "rejected" })[]>(
    REVIEW_QUEUE.slice(0, 3),
  );
  const [log, setLog] = useState<AuditSample[]>(AUDIT_LOG.slice(0, 3));

  const decide = (item: ReviewSample, decision: "approved" | "rejected") => {
    setQueue((q) => q.map((r) => (r.id === item.id ? { ...r, state: decision } : r)));
    setLog((l) => [
      {
        id: (l[0]?.id ?? 3188) + 1,
        at: new Date().toISOString(),
        actor: "Priya Raman",
        action: decision,
        subject: `${item.id} ${item.title}`,
        hash: "a1c94f02",
      },
      ...l,
    ]);
    toast.success(`${decision === "approved" ? "Approved" : "Rejected"} ${item.id}`);
  };

  return (
    <Section
      id="review"
      title="Review document pattern"
      description="Each review item is an actionable card. Approved items show a sign-off line in the approved tone; rejected items show struck-through text."
    >
      <div className="grid gap-8 xl:grid-cols-[1.4fr_1fr]">
        <div className="space-y-3">
          {queue.map((item) => {
            const approved = item.state === "approved";
            const rejected = item.state === "rejected";
            return (
              <article key={item.id} className="rounded-md border border-border bg-surface p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2 text-caption">
                      <span className="font-mono text-muted-foreground">{item.gate}</span>
                      {!item.state ? (
                        <span className="rounded-sm bg-stamp-soft px-1.5 py-0.5 font-medium text-stamp">
                          Needs decision
                        </span>
                      ) : null}
                      {item.risk === "high" ? <span className="text-rejected">High risk</span> : null}
                    </div>
                    <p className={cn("font-medium", rejected && "text-muted-foreground line-through")}>{item.title}</p>
                    <p className="text-small text-muted-foreground">
                      {item.dataset}, {formatInt(item.rows)} rows. {item.reason}
                    </p>
                    <p className="font-mono text-caption text-muted-foreground">
                      before: BOB.STONE@EXAMPLE.COM  -&gt;  after: bob.stone@example.com
                    </p>
                  </div>

                  {!item.state ? (
                    <div className="flex shrink-0 gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        className="focus-visible:outline-stamp"
                        onClick={() => decide(item, "approved")}
                      >
                        <Check aria-hidden /> Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        className="focus-visible:outline-stamp"
                        onClick={() => decide(item, "rejected")}
                      >
                        <X aria-hidden /> Reject
                      </Button>
                    </div>
                  ) : null}
                </div>

                {approved ? (
                  <p className="mt-3 border-t border-border pt-2 text-caption font-medium text-approved">
                    Approved by Priya Raman, just now
                  </p>
                ) : rejected ? (
                  <p className="mt-3 border-t border-border pt-2 text-caption font-medium text-rejected">
                    Rejected by Priya Raman, just now
                  </p>
                ) : null}
              </article>
            );
          })}

          {queue.some((q) => q.state) ? (
            <Button variant="ghost" size="sm" onClick={() => setQueue(REVIEW_QUEUE.slice(0, 3))}>
              Reset review sample
            </Button>
          ) : null}
        </div>

        <div>
          <h3 className="mb-2 text-subsection">Audit trail</h3>
          <ol className="divide-y divide-border border-t border-border">
            {log.map((e) => (
              <li key={e.id} className="py-2.5 text-small">
                <p>
                  <span className="font-medium">{e.actor}</span>{" "}
                  <span className="text-muted-foreground">{e.action}</span> {e.subject}
                </p>
                <p className="font-mono text-caption text-muted-foreground">
                  #{e.id} · {e.hash}
                </p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </Section>
  );
}
