"use client";

import { PageHeader } from "@/components/feedback/states";

import { ControlsSection, ReviewSection } from "./components-demo";
import { DataSection, StatesSection } from "./data-demo";
import { ColourSection, LayerSection, SpaceSection, TypeSection } from "./foundations";

const CONTENTS = [
  ["colour", "Colour"],
  ["type", "Typography"],
  ["space", "Shape and layers"],
  ["layers", "Stage line and table"],
  ["controls", "Controls and status"],
  ["review", "Review document"],
  ["data", "Data display"],
  ["states", "Empty state"],
];

export function DesignSystem() {
  return (
    <div>
      <PageHeader
        title="Design system"
        description="Ledger and stamp tokens, Newsreader titles, IBM Plex Sans and Mono, 4px radii, and 1px rules."
      />
      <div className="grid gap-10 xl:grid-cols-[10rem_1fr]">
        <nav aria-label="On this page" className="hidden xl:block">
          <ol className="sticky top-20 space-y-1.5 text-small">
            {CONTENTS.map(([id, label]) => (
              <li key={id}>
                <a href={`#${id}`} className="block text-muted-foreground hover:text-foreground">
                  {label}
                </a>
              </li>
            ))}
          </ol>
        </nav>
        <div className="min-w-0 space-y-12">
          <ColourSection />
          <TypeSection />
          <SpaceSection />
          <LayerSection />
          <ControlsSection />
          <ReviewSection />
          <DataSection />
          <StatesSection />
        </div>
      </div>
    </div>
  );
}
