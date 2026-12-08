import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { GateBadge, ReviewStatusBadge, RiskBadge, StatusBadge } from "./status-badge";

describe("StatusBadge", () => {
  it("always shows an icon and a text label, never colour alone", () => {
    const { container } = render(<StatusBadge tone="danger" label="Failed" />);
    expect(screen.getByText("Failed")).toBeInTheDocument();
    const icon = container.querySelector("svg");
    expect(icon).not.toBeNull();
    expect(icon).toHaveAttribute("aria-hidden");
  });

  it.each([
    ["pending", "Pending"],
    ["approved", "Approved"],
    ["rejected", "Rejected"],
    ["auto_approved", "Auto-approved"],
  ])("labels review status %s as %s", (status, label) => {
    render(<ReviewStatusBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("falls back to the raw status for unknown values", () => {
    render(<ReviewStatusBadge status="something_new" />);
    expect(screen.getByText("something_new")).toBeInTheDocument();
  });

  it("names high risk in words", () => {
    render(<RiskBadge risk="high" />);
    expect(screen.getByText("High risk")).toBeInTheDocument();
  });

  it("shows the gate id and its name as a tooltip", () => {
    render(<GateBadge gate="G6" name="Mapping approval" />);
    expect(screen.getByTitle("G6: Mapping approval")).toBeInTheDocument();
  });
});
