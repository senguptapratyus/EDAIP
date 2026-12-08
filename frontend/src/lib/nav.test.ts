import { describe, expect, it } from "vitest";

import { nextStage, STAGE_TABS, TABS, tabForPath } from "./nav";

// Sidebar order approved in docs/design/BRIEF.md §4 (2026-12-08).
const REQUIRED = [
  "Home", "Review Center", "Discover", "Ingest", "Read scans", "Quality", "Cleaning", "Mapping",
  "Pipelines", "Warehouse", "Reports & dashboards", "Chat", "Audit log", "Settings",
];

describe("navigation", () => {
  it("has every tab from the brief, in order", () => {
    expect(TABS.map((t) => t.label)).toEqual(REQUIRED);
  });

  it("marks unbuilt tabs as planned with a phase", () => {
    for (const t of TABS.filter((x) => x.status === "planned")) {
      expect(t.phase, t.label).toBeGreaterThan(0);
      expect(t.plannedFeatures?.length ?? 0, t.label).toBeGreaterThan(0);
    }
  });

  it("numbers the ten stages 1-10, one gate each, in path order", () => {
    expect(STAGE_TABS.map((t) => t.stage)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    // Plan section 7. G4 (schema and types) has no page until Conversion is built; Quality and Cleaning share G5.
    expect(STAGE_TABS.map((t) => t.gates.join("+"))).toEqual(
      ["G1", "G2", "G3", "G5", "G5", "G6", "G6", "G7", "G8+G9", "G10"],
    );
  });

  it("points each stage to the next", () => {
    expect(nextStage("quality")?.id).toBe("cleaning");
    expect(nextStage("chat")).toBeUndefined();
  });

  it("finds the tab for nested paths", () => {
    expect(tabForPath("/reviews")?.id).toBe("reviews");
    expect(tabForPath("/audit/123")?.id).toBe("audit");
    expect(tabForPath("/")?.id).toBe("home");
  });
});
