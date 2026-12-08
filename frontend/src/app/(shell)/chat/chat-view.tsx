"use client";

import { Send, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { SimpleTable } from "@/components/charts/charts";
import { SqlBlock } from "@/components/data/sql-block";
import { StageFrame } from "@/components/stage/stage-frame";
import { LayerChip } from "@/components/status/layer-chip";
import { StatusBadge } from "@/components/status/status-badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatInt } from "@/lib/format";
import { CHAT_SAMPLE } from "@/lib/sample/harbour-mutual";
import { useWorkspace } from "@/lib/workspace";

interface ChatMessage {
  id: string;
  question: string;
  kind: "answer" | "refusal" | "change_request";
  answer: string;
  sql?: string;
  headers?: string[];
  rows?: (string | number)[][];
  proposedTitle?: string;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: "m-1",
    question: CHAT_SAMPLE.question,
    kind: "answer",
    answer: CHAT_SAMPLE.answer,
    sql: CHAT_SAMPLE.sql,
    headers: ["Product", "Active policies"],
    rows: CHAT_SAMPLE.rows.map((r) => [r.product_code, formatInt(r.active_policies)]),
  },
];

const PRESET_QUESTIONS = [
  "How many active policies does each product have?",
  "Which flood risk bands have the most exposed policies?",
  "Fix policy POL-1042 status to active",
  "Predict next quarter's stock market index",
];

function evaluateQuestion(q: string): ChatMessage {
  const lower = q.toLowerCase();
  if (lower.includes("fix") || lower.includes("update") || lower.includes("delete") || lower.includes("change")) {
    return {
      id: `m-${Date.now()}`,
      question: q,
      kind: "change_request",
      answer:
        "Chat cannot edit data directly. I have drafted this as a change proposal for gate G10 so a reviewer can inspect and approve it before any Silver or Gold table is modified.",
      proposedTitle: `Chat change request: ${q}`,
    };
  }
  if (lower.includes("flood") || lower.includes("exposed") || lower.includes("risk")) {
    return {
      id: `m-${Date.now()}`,
      question: q,
      kind: "answer",
      answer:
        "3,418 policies sit in high flood-risk bands and 6,840 sit in medium bands, based on gold.policies joined to gold.flood_risk_areas.",
      sql: `SELECT f.flood_band, COUNT(*) AS exposed_policies
FROM gold.policies p
JOIN gold.flood_risk_areas f ON p.postcode_prefix = f.postcode_prefix
GROUP BY f.flood_band
ORDER BY exposed_policies DESC
LIMIT 50;`,
      headers: ["Flood band", "Exposed policies"],
      rows: [
        ["high", "3,418"],
        ["medium", "6,840"],
        ["low", "51,647"],
      ],
    };
  }
  if (lower.includes("policy") || lower.includes("policies") || lower.includes("customer") || lower.includes("claim")) {
    return {
      id: `m-${Date.now()}`,
      question: q,
      kind: "answer",
      answer: CHAT_SAMPLE.answer,
      sql: CHAT_SAMPLE.sql,
      headers: ["Product", "Active policies"],
      rows: CHAT_SAMPLE.rows.map((r) => [r.product_code, formatInt(r.active_policies)]),
    };
  }
  return {
    id: `m-${Date.now()}`,
    question: q,
    kind: "refusal",
    answer:
      "Refused: this question is outside the allow-listed Gold tables (gold.policies, gold.customers, gold.claims, gold.flood_risk_areas). Chat only answers from analysed Gold data using read-only SELECT queries.",
  };
}

export function ChatView() {
  const { proposeDemoReview } = useWorkspace();
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [prompt, setPrompt] = useState("");
  const [queuedIds, setQueuedIds] = useState<string[]>([]);

  const ask = (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, evaluateQuestion(trimmed)]);
    setPrompt("");
  };

  return (
    <StageFrame id="chat" hideNext>
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3 text-small">
        <div className="flex flex-wrap items-center gap-2">
          <LayerChip layer="gold" version={1} />
          <span className="text-muted-foreground">
            Allow-listed Gold tables only:{" "}
            <code className="font-mono text-caption text-foreground">
              gold.policies, gold.customers, gold.claims, gold.flood_risk_areas
            </code>
          </span>
        </div>
        <StatusBadge tone="success" label="SELECT-only SQL parser active" />
      </div>

      <div className="space-y-4">
        {messages.map((m) => (
          <article key={m.id} className="space-y-3 rounded-lg border border-border bg-surface p-5">
            <div>
              <p className="text-caption text-muted-foreground">You asked</p>
              <p className="font-medium text-foreground">{m.question}</p>
            </div>

            {m.kind === "refusal" ? (
              <div className="flex items-start gap-2.5 rounded-md border border-warning/40 bg-warning-soft p-3 text-small">
                <ShieldAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
                <p>{m.answer}</p>
              </div>
            ) : (
              <p className="text-body">{m.answer}</p>
            )}

            {m.kind === "change_request" && m.proposedTitle ? (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border bg-surface-2 p-3">
                <span className="text-small text-muted-foreground">
                  Queued as a review proposal instead of mutating data directly.
                </span>
                <Button
                  size="sm"
                  disabled={queuedIds.includes(m.id)}
                  onClick={() => {
                    const id = proposeDemoReview({
                      gate: "G10",
                      title: m.proposedTitle!,
                      dataset: "Policies v2",
                      rows: 1,
                      risk: "high",
                      reason: `Requested in Chat: "${m.question}"`,
                      proposer: "chat:change_request",
                    });
                    setQueuedIds((prev) => [...prev, m.id]);
                    toast.success(`Proposed ${id} under gate G10`);
                  }}
                >
                  {queuedIds.includes(m.id) ? "Sent to G10 review" : "Send to G10 review"}
                </Button>
              </div>
            ) : null}

            {m.sql ? <SqlBlock sql={m.sql} title="SQL" collapsible defaultOpen={false} validated /> : null}
            {m.headers && m.rows ? <SimpleTable headers={m.headers} rows={m.rows} /> : null}
          </article>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(prompt);
        }}
        className="space-y-3 rounded-lg border border-border bg-surface p-4"
      >
        <div className="flex flex-wrap gap-2">
          {PRESET_QUESTIONS.map((q) => (
            <Button key={q} type="button" variant="outline" size="sm" onClick={() => ask(q)}>
              {q}
            </Button>
          ))}
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <Label htmlFor="chat-input" className="sr-only">
            Ask a question about Gold tables
          </Label>
          <Input
            id="chat-input"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Ask about Gold tables, or test a refusal / change request…"
            className="flex-1"
          />
          <Button type="submit" disabled={!prompt.trim()}>
            <Send aria-hidden /> Ask
          </Button>
        </div>
      </form>
    </StageFrame>
  );
}
