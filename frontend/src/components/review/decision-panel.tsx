"use client";

import { Check, ShieldAlert, X } from "lucide-react";
import { useId, useState } from "react";
import { toast } from "sonner";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { ReviewItem } from "@/lib/api/client";
import { useDecideReview } from "@/lib/api/hooks";
import { formatInt } from "@/lib/format";
import { useReviewerName } from "@/lib/reviewer";

import { AffectedRowsTable } from "./affected-rows";

type Decision = "approve" | "reject";

export function ReasonField({
  value,
  onChange,
  required,
  minChars,
  autoFocus,
}: {
  value: string;
  onChange: (v: string) => void;
  required: boolean;
  minChars: number;
  autoFocus?: boolean;
}) {
  const id = useId();
  const length = value.trim().length;
  const short = required && length < minChars;
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between">
        <Label htmlFor={id}>
          Reason {required ? <span className="text-muted-foreground">(required)</span> : <span className="text-muted-foreground">(optional)</span>}
        </Label>
        {required ? (
          <span id={`${id}-count`} className="text-caption text-muted-foreground tabular" aria-live="polite">
            {length} / {minChars} characters minimum
          </span>
        ) : null}
      </div>
      <Textarea
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={required ? "Explain what you checked and why this decision is right." : "Add a note for the audit log."}
        rows={3}
        autoFocus={autoFocus}
        aria-invalid={short && length > 0 ? true : undefined}
        aria-describedby={required ? `${id}-count` : undefined}
      />
    </div>
  );
}

export function DecisionPanel({ item, minChars }: { item: ReviewItem; minChars: number }) {
  const [reviewer, setReviewer] = useReviewerName();
  const [draftName, setDraftName] = useState("");
  const [reason, setReason] = useState("");
  const [confirm, setConfirm] = useState<Decision | null>(null);
  const decide = useDecideReview();
  const nameId = useId();
  const highRisk = item.risk === "high";

  const submit = (decision: Decision) => {
    const name = reviewer || draftName.trim();
    if (!name) return;
    if (!reviewer) setReviewer(name);
    decide.mutate(
      { id: item.id, decision, reviewer: name, reason: reason.trim() || undefined },
      {
        onSuccess: () => {
          setConfirm(null);
          setReason("");
          toast.success(decision === "approve" ? "Approved" : "Rejected", {
            description: "Your decision is recorded in the audit log.",
          });
        },
        onError: (e) => toast.error("Decision not saved", { description: e.message }),
      },
    );
  };

  const nameReady = Boolean(reviewer || draftName.trim());
  const reasonReady = !highRisk || reason.trim().length >= minChars;

  return (
    <div className="space-y-4 rounded-lg border border-border bg-surface-2/50 p-5">
      <div>
        <h3 className="text-body font-semibold">Your decision</h3>
        <p className="mt-0.5 text-body text-muted-foreground">
          {highRisk
            ? "This is a high-risk action. You'll confirm the affected rows and give a reason."
            : "Approving lets the platform apply this change. Rejecting means it is never applied."}
        </p>
      </div>

      {!reviewer ? (
        <div className="space-y-1.5">
          <Label htmlFor={nameId}>Your name</Label>
          <Input id={nameId} value={draftName} onChange={(e) => setDraftName(e.target.value)} placeholder="Recorded with your decision" />
        </div>
      ) : (
        <p className="text-caption text-muted-foreground">
          Deciding as <span className="font-medium text-foreground">{reviewer}</span>
        </p>
      )}

      {!highRisk ? <ReasonField value={reason} onChange={setReason} required={false} minChars={minChars} /> : null}

      <div className="flex flex-wrap gap-2">
        <Button
          onClick={() => (highRisk ? setConfirm("approve") : submit("approve"))}
          disabled={!nameReady || decide.isPending}
        >
          <Check aria-hidden /> Approve
        </Button>
        <Button
          variant="outline"
          className="text-danger hover:bg-danger-soft hover:text-danger"
          onClick={() => (highRisk ? setConfirm("reject") : submit("reject"))}
          disabled={!nameReady || decide.isPending}
        >
          <X aria-hidden /> Reject
        </Button>
      </div>

      <AlertDialog open={confirm !== null} onOpenChange={(open) => !open && setConfirm(null)}>
        <AlertDialogContent className="sm:max-w-2xl">
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <ShieldAlert aria-hidden className="size-5 text-danger" />
              {confirm === "approve" ? "Approve high-risk action?" : "Reject high-risk action?"}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {item.title}.{" "}
              {item.affected_row_count
                ? `${formatInt(item.affected_row_count)} row(s) affected.`
                : "Check the details before deciding."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {item.affected_rows.length ? (
            <AffectedRowsTable rows={item.affected_rows} total={item.affected_row_count} height={220} />
          ) : null}
          <ReasonField value={reason} onChange={setReason} required minChars={minChars} autoFocus />
          <AlertDialogFooter>
            <AlertDialogCancel>Go back</AlertDialogCancel>
            <Button
              variant={confirm === "reject" ? "outline" : "default"}
              className={confirm === "reject" ? "text-danger hover:bg-danger-soft hover:text-danger" : undefined}
              disabled={!reasonReady || decide.isPending}
              onClick={() => confirm && submit(confirm)}
            >
              {confirm === "approve" ? <Check aria-hidden /> : <X aria-hidden />}
              {confirm === "approve" ? "Approve with reason" : "Reject with reason"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
