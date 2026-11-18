import { describe, expect, it, jest } from "bun:test";
import { createRef } from "react";
import { render, screen } from "@testing-library/react";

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
  panelRef: createRef<HTMLDivElement>(),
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


});
