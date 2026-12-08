"use client";

import { Check } from "lucide-react";

import { DATASETS } from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";

import { Panel, Section, Specimen, Swatch } from "./parts";

export function ColourSection() {
  return (
    <Section
      id="colour"
      title="Colour: ledger and stamp"
      description="Warm paper and ink text. One stamp colour (#C8381A light, #E5593A dark) reserved strictly for items that need a decision."
    >
      <div className="grid gap-8 lg:grid-cols-2">
        <div>
          <h3 className="mb-2 text-subsection">Paper, ink and rules</h3>
          <Panel className="py-0">
            <Swatch token="--background" name="Background (paper)" kind="surface" />
            <Swatch token="--surface" name="Surface" kind="surface" />
            <Swatch token="--foreground" name="Ink" min={4.5} />
            <Swatch token="--muted-foreground" name="Muted text" min={4.5} />
            <Swatch token="--border" name="Rule" kind="surface" />
          </Panel>
        </div>

        <div>
          <h3 className="mb-2 text-subsection">Stamp and decision tones</h3>
          <Panel className="py-0">
            <Swatch token="--stamp" name="Stamp (needs a decision)" min={4.5} />
            <Swatch token="--approved" name="Approved" min={4.5} />
            <Swatch token="--held" name="Held" min={3} kind="mark" />
            <Swatch token="--rejected" name="Rejected" min={4.5} />
            <Swatch token="--bronze-mark" name="Bronze layer square" min={3} kind="mark" />
            <Swatch token="--silver-mark" name="Silver layer square" min={3} kind="mark" />
            <Swatch token="--gold-mark" name="Gold layer square" min={3} kind="mark" />
          </Panel>
        </div>
      </div>
    </Section>
  );
}

const TYPE_ROLES = [
  { cls: "text-page font-serif", role: "Page title (Newsreader)", spec: "28 / 34 · 500", sample: "Review Center" },
  { cls: "text-report text-page font-serif", role: "Report title (Newsreader)", spec: "28 / 34 · 500", sample: "Harbour Mutual Gold Summary" },
  { cls: "text-section", role: "Section heading", spec: "18 / 26 · 600", sample: "Waiting for you" },
  { cls: "text-subsection", role: "Panel heading", spec: "15 / 22 · 600", sample: "Before and after" },
  { cls: "text-body", role: "Body (IBM Plex Sans)", spec: "14 / 22 · 400", sample: "5 decisions are waiting. Customers is held at Cleaning." },
  { cls: "text-small", role: "Table cell, secondary", spec: "13 / 20 · 400", sample: "Proposed by rule:edaip_dq at 07:43" },
  { cls: "text-caption", role: "Caption, hint", spec: "12 / 16 · 400", sample: "Updated 8 Dec 2026, 07:42" },
  { cls: "font-mono text-data", role: "Data (IBM Plex Mono)", spec: "13 / 20 · tabular", sample: "LEG_CLAIM.CLM_STAT  88.5 -> 92.9  48,212" },
];

export function TypeSection() {
  return (
    <Section
      id="type"
      title="Typography"
      description="Newsreader for page and report titles only. IBM Plex Sans for interface and body. IBM Plex Mono with tabular figures for numbers, SQL, IDs and file paths. Sentence case everywhere."
    >
      <Panel className="py-0">
        {TYPE_ROLES.map((t) => (
          <Specimen key={t.role} label={t.role} note={t.spec}>
            <p className={cn(t.cls, "truncate tabular")}>{t.sample}</p>
          </Specimen>
        ))}
      </Panel>
    </Section>
  );
}

export function SpaceSection() {
  return (
    <Section
      id="space"
      title="Shape, rules and shadows"
      description="4px radius everywhere, except the pending count pill. No shadows. Things sit directly on the page separated by whitespace and 1px rules; only actionable items use cards."
    >
      <div className="grid gap-8 lg:grid-cols-3">
        <div>
          <h3 className="mb-2 text-subsection">Radius (4px)</h3>
          <div className="flex items-center gap-4 border-t border-border pt-3">
            <div className="flex size-12 items-center justify-center rounded-sm border border-border-strong bg-surface font-mono text-caption">
              4px
            </div>
            <span className="inline-flex h-5 items-center rounded-full bg-stamp px-2 font-mono text-caption font-medium text-stamp-ink tabular">
              5
            </span>
            <p className="text-caption text-muted-foreground">Count badge is the only pill.</p>
          </div>
        </div>

        <div>
          <h3 className="mb-2 text-subsection">Layers (8px square + word)</h3>
          <ul className="divide-y divide-border border-t border-border">
            {(
              [
                ["Bronze", "bg-bronze-mark", "Raw, unchanged"],
                ["Silver", "bg-silver-mark", "Validated, versioned"],
                ["Gold", "bg-gold-mark", "Ready for analysis"],
              ] as const
            ).map(([label, mark, hint]) => (
              <li key={label} className="flex items-center justify-between py-2 text-small">
                <span className="inline-flex items-center gap-2 font-medium text-foreground">
                  <span aria-hidden className={cn("size-2 shrink-0", mark)} />
                  {label}
                </span>
                <span className="text-caption text-muted-foreground">{hint}</span>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <h3 className="mb-2 text-subsection">Quality score display</h3>
          <div className="border-t border-border pt-3">
            <p className="font-mono text-figure tabular">
              88.5 <span className="text-muted-foreground">-&gt;</span> 92.9
            </p>
            <p className="mt-1 text-caption text-muted-foreground">
              Plain mono figure with change beside it. No gauges or rings.
            </p>
          </div>
        </div>
      </div>
    </Section>
  );
}

const STAGE_LINE = [
  { id: "discover", label: "Discover", state: "done" },
  { id: "ingest", label: "Ingest", state: "done" },
  { id: "ocr", label: "OCR", state: "done" },
  { id: "quality", label: "Quality", state: "done" },
  { id: "cleaning", label: "Cleaning", state: "current" },
  { id: "mapping", label: "Mapping", state: "future" },
  { id: "pipelines", label: "Pipelines", state: "future" },
  { id: "warehouse", label: "Warehouse", state: "future" },
  { id: "reports", label: "Reports", state: "future" },
] as const;

export function LayerSection() {
  return (
    <Section
      id="layers"
      title="Pipeline stage line and datasets"
      description="The stage line belongs on the dataset page only, as one quiet non-wrapping line that scrolls horizontally on narrow screens."
    >
      <div className="space-y-6">
        <div className="overflow-x-auto border-y border-border py-3">
          <ol className="flex min-w-max items-center gap-5 whitespace-nowrap text-small" aria-label="Dataset stages">
            {STAGE_LINE.map((s, idx) => (
              <li key={s.id} className="flex items-center gap-1.5">
                {s.state === "done" ? <Check aria-hidden className="size-3.5 text-muted-foreground" /> : null}
                <span
                  className={cn(
                    s.state === "current" ? "font-semibold text-foreground" : "text-muted-foreground",
                  )}
                >
                  {s.label}
                </span>
                {idx < STAGE_LINE.length - 1 ? (
                  <span aria-hidden className="ml-3 text-border-strong">
                    /
                  </span>
                ) : null}
              </li>
            ))}
          </ol>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-small">
            <thead>
              <tr className="border-b border-border-strong text-left text-caption font-medium text-muted-foreground">
                <th scope="col" className="py-2 pr-4">Dataset</th>
                <th scope="col" className="px-4 py-2">Layer</th>
                <th scope="col" className="px-4 py-2 text-right">Rows</th>
                <th scope="col" className="px-4 py-2">Stage</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {DATASETS.map((d) => (
                <tr key={d.id} className="h-11">
                  <td className="py-2 pr-4 font-medium text-foreground">{d.name}</td>
                  <td className="px-4 py-2">
                    <span className="inline-flex items-center gap-2">
                      <span
                        aria-hidden
                        className={cn(
                          "size-2 shrink-0",
                          d.layer === "bronze"
                            ? "bg-bronze-mark"
                            : d.layer === "silver"
                              ? "bg-silver-mark"
                              : "bg-gold-mark",
                        )}
                      />
                      <span className="capitalize">{d.layer}</span>
                      <span className="font-mono text-caption text-muted-foreground">v{d.version}</span>
                    </span>
                  </td>
                  <td className="px-4 py-2 text-right font-mono tabular">{d.rows.toLocaleString("en-GB")}</td>
                  <td className="px-4 py-2 text-muted-foreground">
                    {d.layer === "bronze" ? "Ingest" : d.layer === "silver" ? "Cleaning" : "Reports"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Section>
  );
}
