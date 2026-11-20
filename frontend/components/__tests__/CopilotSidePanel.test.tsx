import { afterEach, beforeEach, describe, expect, it, jest } from "bun:test";
import { act, fireEvent, render, screen } from "@testing-library/react";

import { CopilotSidePanel } from "../CopilotSidePanel";

jest.mock("@/components/parts/CopilotPanelBody", () => ({
  CopilotPanelBody: () => null,
}));

const originalMatchMedia = window.matchMedia;
let wide = false;
let listeners: Array<() => void> = [];

function setWide(next: boolean) {
  wide = next;
  act(() => {
    for (const listener of listeners) listener();
  });
}

beforeEach(() => {
  wide = false;
  listeners = [];
  window.matchMedia = ((query: string) =>
    ({
      matches: query.includes("1280") ? wide : false,
      media: query,
      addEventListener: (_event: string, listener: () => void) => {
        listeners.push(listener);
      },
      removeEventListener: (_event: string, listener: () => void) => {
        listeners = listeners.filter((entry) => entry !== listener);
      },
      addListener: () => {},
      removeListener: () => {},
      onchange: null,
      dispatchEvent: () => false,
    }) as unknown as MediaQueryList) as typeof window.matchMedia;
  window.localStorage.setItem("copilot-panel-open", "false");
});

afterEach(() => {
  window.matchMedia = originalMatchMedia;
  window.localStorage.clear();
});

describe("<CopilotSidePanel> responsive sheet", () => {
  it("closes from the X button and stops blocking the page", () => {
    render(<CopilotSidePanel />);

    fireEvent.click(screen.getByLabelText("Open assistant panel"));
    expect(
      screen.getByTestId("copilot-sheet").getAttribute("aria-hidden"),
    ).toBe("false");
    expect(screen.getByTestId("copilot-backdrop").className).toContain(
      "pointer-events-auto",
    );

    fireEvent.click(screen.getByLabelText("Close assistant panel"));

    const sheet = screen.getByTestId("copilot-sheet");
    expect(sheet.getAttribute("aria-hidden")).toBe("true");
    expect(sheet.className).toContain("[transform:translateX(100%)]");
    expect(sheet.className).toContain("pointer-events-none");
    expect(screen.getByTestId("copilot-backdrop").className).toContain(
      "pointer-events-none",
    );
  });

  it("remounts the mobile sheet closed after crossing the wide breakpoint", () => {
    render(<CopilotSidePanel />);

    fireEvent.click(screen.getByLabelText("Open assistant panel"));
    expect(
      screen.getByTestId("copilot-sheet").getAttribute("aria-hidden"),
    ).toBe("false");

    setWide(true);
    expect(screen.queryByTestId("copilot-sheet")).toBeNull();

    setWide(false);
    const sheet = screen.getByTestId("copilot-sheet");
    expect(sheet.getAttribute("aria-hidden")).toBe("true");
    expect(sheet.className).toContain("[transform:translateX(100%)]");
    expect(sheet.className).toContain("pointer-events-none");
  });
});
