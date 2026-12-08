"use client";

import { Check, ChevronRight, Copy, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const KEYWORDS = new Set(
  ("select from where group by order having limit offset join left right inner outer full on as and or not in is " +
    "null like ilike between case when then else end distinct count sum avg min max with union all asc desc cast " +
    "coalesce over partition interval date true false").split(" "),
);

type Token = { text: string; kind: "kw" | "str" | "num" | "comment" | "plain" };

/** A tiny SQL tokenizer: enough to colour keywords, strings, numbers and comments. Display only. */
export function tokenizeSql(sql: string): Token[] {
  const out: Token[] = [];
  const re = /(--[^\n]*)|('(?:[^']|'')*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)|(\s+|.)/g;
  for (const m of sql.matchAll(re)) {
    if (m[1]) out.push({ text: m[1], kind: "comment" });
    else if (m[2]) out.push({ text: m[2], kind: "str" });
    else if (m[3]) out.push({ text: m[3], kind: "num" });
    else if (m[4]) out.push({ text: m[4], kind: KEYWORDS.has(m[4].toLowerCase()) ? "kw" : "plain" });
    else out.push({ text: m[0], kind: "plain" });
  }
  return out;
}

const KIND_CLASS: Record<Token["kind"], string> = {
  kw: "text-brand font-medium",
  str: "text-warning",
  num: "text-info",
  comment: "text-muted-foreground italic",
  plain: "",
};

/**
 * Read-only SQL with light syntax colour, a copy button and a note that it was checked
 * (SELECT only, allow-listed Gold tables). Collapsible: under a chat answer it starts closed and
 * expands smoothly when asked.
 */
export function SqlBlock({
  sql,
  title = "SQL",
  validated = true,
  collapsible = false,
  defaultOpen = true,
  className,
}: {
  sql: string;
  title?: string;
  /** Show the "checked: SELECT only" note. */
  validated?: boolean;
  collapsible?: boolean;
  defaultOpen?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(collapsible ? defaultOpen : true);
  const [copied, setCopied] = useState(false);
  const bodyId = useId();
  const reduce = useReducedMotion();
  const closed = reduce ? { opacity: 0 } : { height: 0, opacity: 0 };

  async function copy() {
    try {
      await navigator.clipboard.writeText(sql);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className={cn("overflow-hidden rounded-md border border-border bg-surface-2", className)}>
      <div className="flex h-9 items-center gap-2 border-b border-border px-2 pl-3 text-caption text-muted-foreground">
        {collapsible ? (
          <button
            type="button"
            aria-expanded={open}
            aria-controls={bodyId}
            onClick={() => setOpen((o) => !o)}
            className="-ml-1 inline-flex items-center gap-1 rounded-xs px-1 font-medium text-foreground hover:bg-hover"
          >
            <ChevronRight aria-hidden className={cn("size-3.5 transition-transform duration-200", open && "rotate-90")} />
            {open ? `Hide ${title}` : `Show ${title}`}
          </button>
        ) : (
          <span className="font-medium text-foreground">{title}</span>
        )}
        {validated ? (
          <span className="inline-flex items-center gap-1">
            <ShieldCheck aria-hidden className="size-3.5 text-success" />
            Checked: read-only, Gold tables only
          </span>
        ) : null}
        <Button variant="ghost" size="xs" className="ml-auto" onClick={copy} aria-label="Copy SQL">
          {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
          <span aria-live="polite">{copied ? "Copied" : "Copy"}</span>
        </Button>
      </div>
      <AnimatePresence initial={false}>
        {open ? (
          <motion.div
            id={bodyId}
            key="body"
            initial={closed}
            animate={{ height: "auto", opacity: 1 }}
            exit={closed}
            transition={{ duration: 0.25, ease: [0.2, 0, 0, 1] }}
          >
            <pre className="overflow-x-auto px-3 py-2.5 font-mono text-data leading-relaxed" tabIndex={0}>
              <code>
                {tokenizeSql(sql).map((t, i) =>
                  t.kind === "plain" ? t.text : (
                    <span key={i} className={KIND_CLASS[t.kind]}>
                      {t.text}
                    </span>
                  ),
                )}
              </code>
            </pre>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
