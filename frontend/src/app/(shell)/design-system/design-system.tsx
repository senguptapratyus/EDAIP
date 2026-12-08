"use client";

import { PageHeader } from "@/components/feedback/states";

import { ControlsSection, OverlaySection, ReviewSection } from "./components-demo";
import { DataSection, StatesSection } from "./data-demo";
import { ColourSection, LayerSection, MotionSection, SpaceSection, TypeSection } from "./foundations";

const CONTENTS = [
  ["colour", "Colour"],
  ["type", "Typography"],
  ["space", "Space and shape"],
  ["motion", "Motion"],
  ["layers", "Layer marks"],
  ["controls", "Controls"],
  ["review", "Review pattern"],
  ["overlays", "Drawer, palette"],
  ["data", "Data display"],
  ["states", "States"],
];

/**
 * The design system, rendered with the real components and the Harbour Mutual sample data.
 * Tokens live in src/styles/tokens.css; guidelines in docs/design/.
 */
export function DesignSystem() {
  return (
    <div>
      <PageHeader
        eyebrow="Reference"
        title="Design system"
        description="Tokens, components and patterns, using the Harbour Mutual sample data. Change the accent, fonts or radius in src/styles/tokens.css and every screen follows."
      />
      <div className="grid gap-10 xl:grid-cols-[10rem_1fr]">
        <nav aria-label="On this page" className="hidden xl:block">
          <ol className="sticky top-20 space-y-1 text-small">
            {CONTENTS.map(([id, label], i) => (
              <li key={id}>
                <a href={`#${id}`} className="grid grid-cols-[1.75rem_1fr] text-muted-foreground hover:text-foreground">
                  <span className="font-mono text-caption tabular">{String(i + 1).padStart(2, "0")}</span>
                  {label}
                </a>
              </li>
            ))}
          </ol>
        </nav>
        <div className="min-w-0 space-y-14">
          <ColourSection />
          <TypeSection />
          <SpaceSection />
          <MotionSection />
          <LayerSection />
          <ControlsSection />
          <ReviewSection />
          <OverlaySection />
          <DataSection />
          <StatesSection />
        </div>
      </div>
    </div>
  );
}
