import { describe, expect, it } from "vitest";

import { TABS, tabForPath } from "./nav";

const REQUIRED = [
  "Home", "Discover", "Ingestion", "OCR", "Conversion", "Quality", "Cleaning", "Mapping",
  "Pipelines", "Warehouse", "Reports", "Dashboard", "Chat", "Review Center", "Audit Log", "Admin",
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

  it("finds the tab for nested paths", () => {
    expect(tabForPath("/reviews")?.id).toBe("reviews");
    expect(tabForPath("/audit/123")?.id).toBe("audit");
    expect(tabForPath("/")?.id).toBe("home");
  });
});
