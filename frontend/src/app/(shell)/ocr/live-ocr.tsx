"use client";

import { FileScan } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback/states";
import { StageFrame } from "@/components/stage/stage-frame";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { StatusBadge, type Tone } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Schemas } from "@/lib/api/client";
import { useOcrDocuments, useProposeCorrection, useSystemInfo } from "@/lib/api/hooks";
import { useReviewerName } from "@/lib/reviewer";
import { cn } from "@/lib/utils";

type Doc = Schemas["OcrDocumentOut"];
type Field = Schemas["OcrFieldOut"];

const DOC_TONE: Record<string, Tone> = {
  queued: "neutral",
  running: "info",
  done: "success",
  failed: "danger",
  unavailable: "warning",
};
const FIELD_LABEL: Record<string, [Tone, string]> = {
  auto_approved: ["info", "Auto-pass"],
  pending: ["warning", "Needs G3"],
  approved: ["success", "Confirmed"],
  rejected: ["danger", "Rejected"],
  corrected: ["success", "Corrected"],
};

function pageSize(doc: Doc, page: number): [number, number] | null {
  const pages = (doc.preprocessing.pages as { page: number; size?: number[] }[] | undefined) ?? [];
  const size = pages.find((p) => p.page === page)?.size;
  return size && size.length === 2 ? [size[0], size[1]] : null;
}

function PageView({ doc, page, fields, active, onPick }: {
  doc: Doc;
  page: number;
  fields: Field[];
  active: string | null;
  onPick: (id: string) => void;
}) {
  const size = pageSize(doc, page);
  return (
    <div className="relative overflow-hidden rounded-md border border-border bg-surface-2">
      {/* The cleaned page the engine read, so boxes line up with what it saw. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`/api/v1/ocr/documents/${doc.id}/pages/${page}.png`} alt={`Page ${page} of ${doc.document_name}`} className="block w-full" />
      {size &&
        fields
          .filter((f) => f.page === page && f.bbox.length === 4 && Number(f.bbox[2]) > 0)
          .map((f) => {
            const [x0, y0, x1, y1] = f.bbox.map(Number);
            return (
              <button
                key={f.id}
                type="button"
                aria-label={`Field ${f.name}`}
                onClick={() => onPick(f.id)}
                className={cn(
                  "absolute rounded-xs border-2",
                  f.review_status === "pending" ? "border-warning" : "border-primary/60",
                  active === f.id && "ring-2 ring-primary/30",
                )}
                style={{
                  left: `${(x0 / size[0]) * 100}%`,
                  top: `${(y0 / size[1]) * 100}%`,
                  width: `${((x1 - x0) / size[0]) * 100}%`,
                  height: `${((y1 - y0) / size[1]) * 100}%`,
                }}
              />
            );
          })}
    </div>
  );
}

function FieldRow({ field, threshold, user, active }: { field: Field; threshold: number; user: string; active: boolean }) {
  const correct = useProposeCorrection();
  const [value, setValue] = useState(field.corrected_value ?? field.value);
  const [reason, setReason] = useState("");
  const [tone, label] = FIELD_LABEL[field.review_status] ?? ["neutral", field.review_status];
  const changed = value.trim() !== field.value;
  return (
    <li id={`field-${field.id}`} className={cn("space-y-2 py-3.5 first:pt-1 last:pb-1", active && "bg-surface-2")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Label htmlFor={`ocr-${field.id}`} className="text-body font-medium">
            {field.name}
          </Label>
          <span className="ml-2 font-mono text-caption text-muted-foreground">p.{field.page}</span>
        </div>
        <div className="flex items-center gap-2">
          <ConfidenceMeter value={field.confidence} threshold={threshold} />
          <StatusBadge tone={tone} label={label} />
        </div>
      </div>
      <div className="grid gap-2 sm:grid-cols-[1fr_1fr] sm:items-center">
        <div className="rounded-md border border-border bg-surface-2 px-2.5 py-1.5 font-mono text-data text-muted-foreground">
          Read: {field.value}
        </div>
        <Input
          id={`ocr-${field.id}`}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          className="font-mono text-data"
          aria-label={`Corrected value for ${field.name}`}
          disabled={field.review_status === "corrected"}
        />
      </div>
      {changed && field.review_status !== "corrected" && (
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-56 flex-1 space-y-1.5">
            <Label htmlFor={`why-${field.id}`}>Why?</Label>
            <Input id={`why-${field.id}`} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. letter O read for zero" />
          </div>
          <Button
            size="sm"
            disabled={!reason.trim() || !user || correct.isPending}
            onClick={() =>
              correct.mutate(
                { fieldId: field.id, user, value: value.trim(), reason },
                {
                  onSuccess: () => {
                    setReason("");
                    toast.success("Correction sent to G3", { description: "It counts once a reviewer approves it." });
                  },
                  onError: (e) => toast.error(e.message),
                },
              )
            }
          >
            Propose correction (G3)
          </Button>
        </div>
      )}
      {field.review_status === "corrected" && (
        <p className="text-caption text-muted-foreground">
          Corrected by {field.corrected_by}: {field.correction_reason}
        </p>
      )}
    </li>
  );
}

export function LiveOcrView() {
  const docs = useOcrDocuments();
  const info = useSystemInfo();
  const [user] = useReviewerName();
  const [docId, setDocId] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [active, setActive] = useState<string | null>(null);
  const threshold =
    (info.data?.thresholds as { ocr?: { auto_approve?: number } } | undefined)?.ocr?.auto_approve ?? 0.8;
  const doc = docs.data?.items.find((d) => d.id === docId) ?? docs.data?.items[0];

  return (
    <StageFrame
      id="ocr"
      actions={
        <Button asChild variant="outline">
          <Link href="/reviews">Open G3 reviews</Link>
        </Button>
      }
    >
      {!user && (
        <p className="text-caption text-muted-foreground">
          Enter your name on the Ingest page or in the Review Center before proposing corrections.
        </p>
      )}
      {docs.isLoading ? (
        <ListSkeleton rows={3} />
      ) : docs.isError ? (
        <ErrorState error={docs.error} onRetry={() => docs.refetch()} />
      ) : !doc ? (
        <EmptyState
          icon={FileScan}
          title="No scanned documents yet"
          description="Images and scanned PDFs are read here once their landed data passes G2."
        />
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            {docs.data?.items.map((d) => (
              <Button
                key={d.id}
                variant={d.id === doc.id ? "secondary" : "outline"}
                size="sm"
                onClick={() => {
                  setDocId(d.id);
                  setPage(1);
                  setActive(null);
                }}
              >
                <FileScan aria-hidden />
                <span className="font-mono text-data">{d.document_name}</span>
                <StatusBadge tone={DOC_TONE[d.status] ?? "neutral"} label={d.status} />
              </Button>
            ))}
          </div>

          {doc.status !== "done" ? (
            <div className="rounded-lg border border-border bg-surface p-5">
              <StatusBadge tone={DOC_TONE[doc.status] ?? "neutral"} label={doc.status} />
              <p className="mt-2 text-body">{doc.error ?? "Waiting for the OCR worker."}</p>
            </div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
              <section aria-labelledby="scan-pane" className="space-y-3 rounded-lg border border-border bg-surface p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
                  <div>
                    <h2 id="scan-pane" className="text-subsection">
                      {doc.document_name}
                    </h2>
                    <p className="text-caption text-muted-foreground">
                      {doc.page_count} page(s) · {doc.engine === "text_layer" ? "text layer, no OCR needed" : `${doc.engine} ${doc.engine_version ?? ""}`}
                      {" · "}threshold {threshold.toFixed(2)}
                    </p>
                  </div>
                  {(doc.page_count ?? 1) > 1 && (
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                        Previous
                      </Button>
                      <span className="text-caption">
                        {page} / {doc.page_count}
                      </span>
                      <Button size="sm" variant="ghost" disabled={page >= (doc.page_count ?? 1)} onClick={() => setPage((p) => p + 1)}>
                        Next
                      </Button>
                    </div>
                  )}
                </div>
                <PageView
                  doc={doc}
                  page={page}
                  fields={doc.fields}
                  active={active}
                  onPick={(id) => {
                    setActive(id);
                    document.getElementById(`field-${id}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
                  }}
                />
              </section>

              <section aria-labelledby="fields-pane" className="rounded-lg border border-border bg-surface p-5">
                <h2 id="fields-pane" className="mb-1 text-subsection">
                  Fields, weakest first
                </h2>
                <p className="mb-3 border-b border-border pb-2 text-caption text-muted-foreground">
                  A field&apos;s confidence is its least certain word. What OCR read is never overwritten.
                </p>
                {doc.fields.length ? (
                  <ul className="divide-y divide-border">
                    {doc.fields.map((f) => (
                      <FieldRow key={f.id} field={f} threshold={threshold} user={user} active={active === f.id} />
                    ))}
                  </ul>
                ) : (
                  <p className="text-caption text-muted-foreground">No “Label: value” fields were found on this document.</p>
                )}
              </section>
            </div>
          )}
        </>
      )}
    </StageFrame>
  );
}
