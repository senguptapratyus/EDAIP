"use client";

import { Play } from "lucide-react";
import { useState } from "react";

import { ScoreGauge } from "@/components/charts/score-gauge";
import { DimensionBars } from "@/components/charts/dimension-bars";
import { LayerChip, layerRule } from "@/components/status/layer-chip";
import { Button } from "@/components/ui/button";
import { Stepper, type StepStatus } from "@/components/ui/stepper";
import {
  DATASETS,
  type Layer,
  QUALITY_DIMENSIONS,
  QUALITY_OVERALL,
  QUALITY_PREVIOUS,
  STAGES,
} from "@/lib/sample/harbour-mutual";
import { cn } from "@/lib/utils";

import { Panel, Section, Specimen, Swatch } from "./parts";

export function ColourSection() {
  return (
    <Section
      id="colour"
      index="01"
      title="Colour"
      description="Paper and ink, one accent, muted status colours, and the three layer marks. Ratios are measured live from the rendered theme; switch themes to see the dark values."
    >
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel>
          <h3 className="mb-2 text-subsection">Paper and ink</h3>
          <Swatch token="--background" name="Page" kind="surface" />
          <Swatch token="--surface" name="Panel" kind="surface" />
          <Swatch token="--surface-2" name="Sunken (headers, code)" kind="surface" />
          <Swatch token="--foreground" name="Ink" min={4.5} />
          <Swatch token="--muted-foreground" name="Secondary ink" min={4.5} />
          <Swatch token="--input" name="Control border" min={3} kind="mark" />
        </Panel>
        <Panel>
          <h3 className="mb-2 text-subsection">Accent and status</h3>
          <Swatch token="--brand" name="Accent: primary action, focus, links" min={4.5} />
          <Swatch token="--success" name="Success (sage)" min={4.5} />
          <Swatch token="--warning" name="Warning (ochre)" min={4.5} />
          <Swatch token="--danger" name="Danger (brick)" min={4.5} />
          <Swatch token="--info" name="Info (slate blue)" min={4.5} />
          <p className="mt-2 text-caption text-muted-foreground">Status colour always comes with an icon and a word.</p>
        </Panel>
        <Panel>
          <h3 className="mb-2 text-subsection">Medallion layers</h3>
          <Swatch token="--bronze" name="Bronze text" min={4.5} />
          <Swatch token="--silver" name="Silver text" min={4.5} />
          <Swatch token="--gold" name="Gold text" min={4.5} />
          <Swatch token="--bronze-mark" name="Bronze mark" min={3} kind="mark" against="--background" />
          <Swatch token="--silver-mark" name="Silver mark" min={3} kind="mark" against="--background" />
          <Swatch token="--gold-mark" name="Gold mark" min={3} kind="mark" against="--background" />
        </Panel>
        <Panel>
          <h3 className="mb-2 text-subsection">Chart series (fixed order)</h3>
          {[1, 2, 3, 4, 5].map((i) => (
            <Swatch key={i} token={`--chart-${i}`} name={`Series ${i}`} min={3} kind="mark" />
          ))}
          <p className="mt-2 text-caption text-muted-foreground">
            Checked for colour-vision deficiency. A sixth series folds into “Other”; it never gets a new colour.
          </p>
        </Panel>
      </div>
    </Section>
  );
}

const TYPE_ROLES = [
  { cls: "text-page", role: "Page title", spec: "24 / 32 · 600", sample: "Quality" },
  { cls: "text-section", role: "Section", spec: "18 / 28 · 600", sample: "Failed rules" },
  { cls: "text-subsection", role: "Panel heading", spec: "15 / 22 · 600", sample: "Before and after" },
  { cls: "text-body", role: "Body", spec: "14 / 22 · 400", sample: "Lower-case and trim 2,184 email addresses in Customers v3." },
  { cls: "text-small", role: "Table cell, secondary", spec: "13 / 20 · 400", sample: "Proposed by rule:edaip_dq at 07:43" },
  { cls: "text-caption", role: "Caption, hint, axis", spec: "12 / 16 · 400", sample: "Updated 8 Dec 2026, 07:42" },
  { cls: "text-overline uppercase", role: "Group label", spec: "11 / 16 · 500 · +0.07em", sample: "Prepare data" },
  { cls: "font-mono text-data", role: "Data (mono)", spec: "IBM Plex Mono 13 / 20", sample: "LEG_CLAIM.CLM_STAT  0.843  48,212" },
  { cls: "font-mono text-figure", role: "Headline figure", spec: "Plex Mono 32 / 40 · 600", sample: "87.4" },
];

export function TypeSection() {
  return (
    <Section
      id="type"
      index="02"
      title="Typography"
      description="IBM Plex Sans for the interface and IBM Plex Mono for identifiers, SQL and numbers, both self-hosted. Numbers use tabular figures so columns line up."
    >
      <Panel className="py-1">
        {TYPE_ROLES.map((t) => (
          <Specimen key={t.role} label={t.role} note={`${t.spec} · ${t.cls.split(" ")[0]}`}>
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
      index="03"
      title="Space, shape and depth"
      description="An 8px grid (4px half-steps for fine alignment). Small radii from one token. Thin rules instead of shadows; shadows only on things that float."
    >
      <div className="grid gap-6 lg:grid-cols-3">
        <Panel>
          <h3 className="mb-3 text-subsection">8px grid</h3>
          <div className="space-y-2">
            {[1, 2, 3, 4, 6, 8].map((n) => (
              <div key={n} className="flex items-center gap-3">
                <span className="w-10 font-mono text-caption text-muted-foreground tabular">{n * 8}px</span>
                <span className="h-2 rounded-xs bg-brand/70" style={{ width: n * 8 }} />
              </div>
            ))}
          </div>
        </Panel>
        <Panel>
          <h3 className="mb-3 text-subsection">Radius</h3>
          <div className="flex items-end gap-4">
            {[
              ["xs", "chips", "rounded-xs"],
              ["md", "controls", "rounded-md"],
              ["lg", "panels", "rounded-lg"],
              ["xl", "dialogs", "rounded-xl"],
            ].map(([n, use, cls]) => (
              <div key={n} className="text-center">
                <div className={cn("size-12 border border-border-strong bg-surface-2", cls)} />
                <p className="mt-1.5 font-mono text-caption">{n}</p>
                <p className="text-caption text-muted-foreground">{use}</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-caption text-muted-foreground">All derive from --radius (6px).</p>
        </Panel>
        <Panel>
          <h3 className="mb-3 text-subsection">Depth</h3>
          <div className="space-y-3">
            <div className="rounded-lg border border-border bg-surface px-3 py-2 text-small">Panel: 1px rule, no shadow</div>
            <div className="rounded-lg border border-border bg-popover px-3 py-2 text-small shadow-popover">Menu, popover: shadow-popover</div>
            <div className="rounded-xl border border-border bg-popover px-3 py-2 text-small shadow-dialog">Dialog, drawer: shadow-dialog</div>
          </div>
        </Panel>
      </div>
    </Section>
  );
}

const MOTION = [
  ["--duration-fast", "150 ms", "Hover, focus, colour changes"],
  ["--duration-base", "200 ms", "Chips, rows collapsing, drawers, route change"],
  ["--duration-slow", "300 ms", "Charts drawing, bars growing, SQL expanding"],
  ["--duration-count", "700 ms", "The one-off count-up of a score"],
  ["--ease-standard", "cubic-bezier(.2,0,0,1)", "Most transitions"],
  ["--ease-enter / --ease-exit", "decelerate / accelerate", "Things arriving / leaving"],
];

const LAYER_ORDER: Layer[] = ["bronze", "silver", "gold"];

export function MotionSection() {
  const [run, setRun] = useState(0);
  const [layerIndex, setLayerIndex] = useState(0);
  const [doneCount, setDoneCount] = useState(3);
  const steps = STAGES.map((s, i) => ({
    id: s.id,
    label: s.label,
    hint: s.gate,
    status: (s.id === "ocr" ? "skipped" : i < doneCount ? "done" : i === doneCount ? "current" : "upcoming") as StepStatus,
  }));

  return (
    <Section
      id="motion"
      index="04"
      title="Motion"
      description="Motion explains a change and then stops. 150–300 ms, gentle easing, nothing loops in the background, input is never blocked. With reduced motion, movement becomes a fade."
    >
      <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
        <Panel className="py-1">
          {MOTION.map(([token, value, use]) => (
            <div key={token} className="border-b border-border py-2 last:border-b-0">
              <p className="font-mono text-data">{token}</p>
              <p className="text-caption text-muted-foreground">
                <span className="font-mono text-foreground">{value}</span> · {use}
              </p>
            </div>
          ))}
        </Panel>
        <Panel className="space-y-6">
          <div>
            <div className="mb-3 flex items-center justify-between gap-2">
              <h3 className="text-subsection">Stage finished</h3>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setDoneCount((d) => (d >= STAGES.length ? 3 : d + 1))}
              >
                <Play aria-hidden /> Finish stage
              </Button>
            </div>
            <Stepper steps={steps} aria-label="Customers: stages (demo)" />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
            <div>
              <h3 className="text-subsection">Layer change</h3>
              <p className="text-caption text-muted-foreground">Short cross-fade of the chip; no movement.</p>
            </div>
            <div className="flex items-center gap-3">
              <LayerChip layer={LAYER_ORDER[layerIndex]} version={layerIndex === 1 ? 3 : 1} />
              <Button variant="outline" size="sm" onClick={() => setLayerIndex((i) => (i + 1) % 3)}>
                Promote
              </Button>
            </div>
          </div>
          <div className="border-t border-border pt-4">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <h3 className="text-subsection">Quality score</h3>
                <p className="text-caption text-muted-foreground">Counts up once on load, bars grow into place, then still.</p>
              </div>
              <Button variant="outline" size="sm" onClick={() => setRun((r) => r + 1)}>
                <Play aria-hidden /> Replay
              </Button>
            </div>
            <div key={run} className="grid items-center gap-6 sm:grid-cols-[auto_1fr]">
              <ScoreGauge value={QUALITY_OVERALL} previous={QUALITY_PREVIOUS} size={148} />
              <DimensionBars dimensions={QUALITY_DIMENSIONS} target={85} />
            </div>
          </div>
        </Panel>
      </div>
    </Section>
  );
}

export function LayerSection() {
  return (
    <Section
      id="layers"
      index="05"
      title="Layer marks"
      description="Bronze, silver and gold say which layer a dataset is in: a small chip next to its name and a 2px rule on its row. Never a background, button or chart colour."
    >
      <Panel className="p-0">
        <ul className="divide-y divide-border">
          {DATASETS.map((d) => (
            <li key={d.id} className={cn("flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5", layerRule(d.layer))}>
              <span className="min-w-40 font-medium">{d.name}</span>
              <LayerChip layer={d.layer} version={d.version} />
              <span className="font-mono text-caption text-muted-foreground">{d.table}</span>
              <span className="ml-auto truncate text-caption text-muted-foreground">{d.source}</span>
            </li>
          ))}
        </ul>
      </Panel>
    </Section>
  );
}
