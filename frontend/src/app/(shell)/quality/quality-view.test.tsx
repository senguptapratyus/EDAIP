import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import { QualityView } from "./quality-view";

vi.mock("next/navigation", () => ({
  usePathname: () => "/quality",
  useRouter: () => ({ push: vi.fn() }),
}));

describe("QualityView", () => {
  it("renders the quality gauge, dimensions, failed rules, and supports adding a plain-English rule", async () => {
    const user = userEvent.setup();
    render(
      <TooltipProvider>
        <QualityView />
      </TooltipProvider>,
    );

    expect(screen.getByRole("heading", { name: "Quality" })).toBeInTheDocument();
    expect(screen.getByText("Completeness")).toBeInTheDocument();
    expect(screen.getByText("Email address is well formed")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Plain-English rules/i }));
    const input = screen.getByLabelText("Rule in plain English");
    await user.type(input, "Phone numbers must include country prefix");
    await user.click(screen.getByRole("button", { name: /Test rule/i }));

    expect(screen.getByText("Phone numbers must include country prefix")).toBeInTheDocument();
  });
});
