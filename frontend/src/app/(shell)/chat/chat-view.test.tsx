import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import { ChatView } from "./chat-view";

vi.mock("next/navigation", () => ({
  usePathname: () => "/chat",
  useRouter: () => ({ push: vi.fn() }),
}));

describe("ChatView", () => {
  it("refuses out-of-scope questions and routes change requests to G10 review", async () => {
    const user = userEvent.setup();
    render(
      <TooltipProvider>
        <ChatView />
      </TooltipProvider>,
    );

    expect(screen.getAllByText("How many active policies does each product have?").length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole("button", { name: "Predict next quarter's stock market index" }));
    expect(screen.getByText(/Refused: this question is outside the allow-listed Gold tables/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Fix policy POL-1042 status to active" }));
    const sendBtn = screen.getByRole("button", { name: "Send to G10 review" });
    expect(sendBtn).toBeInTheDocument();
    await user.click(sendBtn);
    expect(screen.getByRole("button", { name: "Sent to G10 review" })).toBeDisabled();
  });
});
