import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { isTypingTarget } from "./app-shell";
import { ShortcutsDialog } from "./shortcuts-dialog";

describe("ShortcutsDialog and typing guard", () => {
  it("lists key navigation and review shortcuts when open", () => {
    render(<ShortcutsDialog open onOpenChange={() => {}} />);
    expect(screen.getByText("Keyboard shortcuts")).toBeInTheDocument();
    expect(screen.getByText(/Open command palette/i)).toBeInTheDocument();
    expect(screen.getByText(/Select next review item/i)).toBeInTheDocument();
  });

  it("treats inputs and textareas as typing targets", () => {
    const input = document.createElement("input");
    const textarea = document.createElement("textarea");
    const div = document.createElement("div");

    expect(isTypingTarget(input)).toBe(true);
    expect(isTypingTarget(textarea)).toBe(true);
    expect(isTypingTarget(div)).toBe(false);
  });
});
