"use client";

import { Check, FileScan } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { StageFrame } from "@/components/stage/stage-frame";
import { ConfidenceMeter } from "@/components/status/confidence-meter";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

interface OcrField {
  id: string;
  label: string;
  rawRead: string;
  suggested: string;
  confidence: number;
  bbox: string;
}

interface ScannedDoc {
  id: string;
  filename: string;
  pages: number;
  engine: "PaddleOCR" | "Tesseract fallback";
  excerpt: string[];
  fields: OcrField[];
}

const OCR_THRESHOLD = 0.8;

const DOCS: ScannedDoc[] = [
  {
    id: "doc-1",
    filename: "invoice_0001.pdf",
    pages: 2,
    engine: "PaddleOCR",
    excerpt: [
      "HARBOUR MUTUAL CLAIMS SETTLEMENT",
      "Claim Ref: CLM-2026-04198",
      "Policyholder: Alice Martin",
      "Repair Vendor: Northgate Motors Ltd",
      "Invoice Total: GBP 1,2O4.50",
      "Incident Date: 2026-11-18",
    ],
    fields: [
      { id: "f1", label: "Claim reference", rawRead: "CLM-2026-04198", suggested: "CLM-2026-04198", confidence: 0.96, bbox: "p.2 (110, 84)" },
      { id: "f2", label: "Policyholder", rawRead: "Alice Martin", suggested: "Alice Martin", confidence: 0.94, bbox: "p.2 (110, 128)" },
      { id: "f3", label: "Invoice total", rawRead: "1,2O4.50", suggested: "1,204.50", confidence: 0.62, bbox: "p.2 (412, 310)" },
      { id: "f4", label: "Incident date", rawRead: "2026-11-18", suggested: "2026-11-18", confidence: 0.77, bbox: "p.2 (110, 354)" },
    ],
  },
  {
    id: "doc-2",
    filename: "claim_form_2026_118.pdf",
    pages: 3,
    engine: "Tesseract fallback",
    excerpt: [
      "MOTOR INCIDENT REPORT",
      "Policy No: POL-883412",
      "Postcode: D02 X28S",
      "Assessed Amount: GBP 3,480.00",
    ],
    fields: [
      { id: "f5", label: "Policy number", rawRead: "POL-883412", suggested: "POL-883412", confidence: 0.91, bbox: "p.1 (95, 72)" },
      { id: "f6", label: "Postcode", rawRead: "D02 X28S", suggested: "D02 X285", confidence: 0.68, bbox: "p.1 (95, 198)" },
      { id: "f7", label: "Assessed amount", rawRead: "3,480.00", suggested: "3,480.00", confidence: 0.89, bbox: "p.3 (380, 412)" },
    ],
  },
];

export function OcrView() {
  const { proposeDemoReview } = useWorkspace();
  const [docId, setDocId] = useState(DOCS[0].id);
  const doc = DOCS.find((d) => d.id === docId) ?? DOCS[0];

  const [corrections, setCorrections] = useState<Record<string, string>>(() =>
    Object.fromEntries(DOCS.flatMap((d) => d.fields.map((f) => [f.id, f.suggested]))),
  );

  const lowConfidenceCount = doc.fields.filter((f) => f.confidence < OCR_THRESHOLD).length;

  const submitForG3 = () => {
    const lowFields = doc.fields.filter((f) => f.confidence < OCR_THRESHOLD);
    const id = proposeDemoReview({
      gate: "G3",
      title: `Confirm ${lowFields.length} OCR correction(s) in ${doc.filename}`,
      dataset: doc.filename,
      rows: lowFields.length,
      confidence: lowFields[0]?.confidence ?? 0.7,
      risk: "low",
      reason: lowFields
        .map((f) => `${f.label}: '${f.rawRead}' → '${corrections[f.id] ?? f.suggested}'`)
        .join("; "),
      proposer: `ocr:${doc.engine.toLowerCase().replace(/\s+/g, "_")}`,
    });
    toast.success(`Sent ${id} to Review Center (G3)`, {
      description: `Fields at or above ${OCR_THRESHOLD.toFixed(2)} auto-pass; uncertain fields await approval.`,
    });
  };

  return (
    <StageFrame
      id="ocr"
      actions={
        <Button onClick={submitForG3}>
          <Check aria-hidden /> Propose OCR corrections (G3)
        </Button>
      }
    >
      <div className="flex flex-wrap items-center gap-2">
        {DOCS.map((d) => (
          <Button
            key={d.id}
            variant={d.id === doc.id ? "secondary" : "outline"}
            size="sm"
            onClick={() => setDocId(d.id)}
          >
            <FileScan aria-hidden />
            <span className="font-mono text-data">{d.filename}</span>
            <span className="text-caption text-muted-foreground">({d.engine})</span>
          </Button>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr]">
        <section aria-labelledby="scan-pane" className="rounded-lg border border-border bg-surface p-5">
          <div className="mb-3 flex items-center justify-between border-b border-border pb-2">
            <div>
              <h2 id="scan-pane" className="text-subsection">
                Scan extract · {doc.filename}
              </h2>
              <p className="text-caption text-muted-foreground">
                {doc.pages} pages · {doc.engine} · auto-approve threshold {OCR_THRESHOLD.toFixed(2)}
              </p>
            </div>
            <StatusBadge
              tone={lowConfidenceCount ? "warning" : "success"}
              label={lowConfidenceCount ? `${lowConfidenceCount} below 0.80` : "All high confidence"}
            />
          </div>
          <div className="space-y-1.5 rounded-md border border-border bg-surface-2 p-4 font-mono text-data leading-relaxed">
            {doc.excerpt.map((line) => {
              const flagged = doc.fields.some((f) => f.confidence < OCR_THRESHOLD && line.includes(f.rawRead));
              return (
                <p key={line} className={cn("rounded-xs px-2 py-0.5", flagged && "bg-diff-changed text-foreground")}>
                  {line}
                </p>
              );
            })}
          </div>
        </section>

        <section aria-labelledby="fields-pane" className="rounded-lg border border-border bg-surface p-5">
          <h2 id="fields-pane" className="mb-3 border-b border-border pb-2 text-subsection">
            Extracted fields
          </h2>
          <ul className="divide-y divide-border">
            {doc.fields.map((f) => {
              const needsReview = f.confidence < OCR_THRESHOLD;
              const val = corrections[f.id] ?? f.suggested;
              return (
                <li key={f.id} className="space-y-2 py-3.5 first:pt-1 last:pb-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <Label htmlFor={`ocr-${f.id}`} className="text-body font-medium">
                        {f.label}
                      </Label>
                      <span className="ml-2 font-mono text-caption text-muted-foreground">{f.bbox}</span>
                    </div>
                    <ConfidenceMeter value={f.confidence} threshold={OCR_THRESHOLD} />
                  </div>
                  <div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] sm:items-center">
                    <div className="rounded-md border border-border bg-surface-2 px-2.5 py-1.5 font-mono text-data text-muted-foreground">
                      Read: {f.rawRead}
                    </div>
                    <Input
                      id={`ocr-${f.id}`}
                      value={val}
                      onChange={(e) => setCorrections((prev) => ({ ...prev, [f.id]: e.target.value }))}
                      className="font-mono text-data"
                      aria-label={`Corrected value for ${f.label}`}
                    />
                    {needsReview ? (
                      <StatusBadge tone="warning" label="Needs G3" />
                    ) : (
                      <StatusBadge tone="info" label="Auto-pass" />
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      </div>
    </StageFrame>
  );
}
