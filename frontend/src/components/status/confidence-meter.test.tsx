import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ConfidenceMeter } from "./confidence-meter";

describe("ConfidenceMeter", () => {
  it("exposes value and threshold to assistive technology", () => {
    render(<ConfidenceMeter value={0.83} threshold={0.9} />);
    const meter = screen.getByRole("meter");
    expect(meter).toHaveAttribute("aria-valuenow", "0.83");
    expect(meter).toHaveAccessibleName("Confidence 0.83, threshold 0.90");
    expect(screen.getByText("0.83")).toBeInTheDocument();
  });

  it("says so when there is no score", () => {
    render(<ConfidenceMeter value={null} />);
    expect(screen.getByText("No score")).toBeInTheDocument();
    expect(screen.queryByRole("meter")).toBeNull();
  });
});
