import { describe, expect, it } from "vitest";

import { formatInt, formatRelative, formatScore } from "./format";

describe("format helpers", () => {
  const now = new Date("2026-01-10T12:00:00Z");

  it("describes recent times in plain words", () => {
    expect(formatRelative("2026-01-10T11:59:50Z", now)).toBe("just now");
    expect(formatRelative("2026-01-10T11:30:00Z", now)).toBe("30 min ago");
    expect(formatRelative("2026-01-10T09:00:00Z", now)).toBe("3 h ago");
    expect(formatRelative("2026-01-08T12:00:00Z", now)).toBe("2 d ago");
  });

  it("uses a dash for missing values", () => {
    expect(formatRelative(null)).toBe("—");
    expect(formatInt(undefined)).toBe("—");
    expect(formatScore(null)).toBe("—");
  });

  it("shows scores with two decimals", () => {
    expect(formatScore(0.9)).toBe("0.90");
  });
});
