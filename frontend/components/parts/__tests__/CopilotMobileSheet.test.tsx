import { describe, expect, it, jest } from "bun:test";

import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";

jest.mock("@/components/CopilotKitBoundary", () => ({
  CopilotKitBoundary: ({ children }: { children: ReactNode }) => children,
}));

jest.mock("../../CopilotPanelBody", () => ({
  __esModule: true,
  CopilotPanelBody: () => {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const React = require("react");
    return React.createElement("div", { "data-testid": "copilot-body" });
  },
}));

import { CopilotMobileSheet } from "../CopilotMobileSheet";

const base = {
  subtitle: "Copilot",
  showHistory: false,
  onToggleHistory: () => {},
  onClose: () => {},
  onSelectSession: () => {},
};

describe("CopilotMobileSheet", () => {
  it("does not mount the chat body while the sheet is closed", () => {
    render(<CopilotMobileSheet {...base} isOpen={false} />);
    expect(screen.queryByTestId("copilot-body")).toBeNull();
  });

  it("is off-screen and non-interactive when closed, even without an animation", () => {
    render(<CopilotMobileSheet {...base} isOpen={false} />);
    const sheet = screen.getByTestId("copilot-sheet");
    expect(sheet.getAttribute("aria-hidden")).toBe("true");
    expect(sheet.className).toContain("[transform:translateX(100%)]");
    expect(sheet.className).toContain("pointer-events-none");
  });

  it("is visible and interactive when open", () => {
    render(<CopilotMobileSheet {...base} isOpen />);
    const sheet = screen.getByTestId("copilot-sheet");
    expect(sheet.getAttribute("aria-hidden")).toBe("false");
    expect(sheet.className).toContain("[transform:translateX(0)]");
    expect(sheet.className).not.toContain("pointer-events-none");

  });
});
