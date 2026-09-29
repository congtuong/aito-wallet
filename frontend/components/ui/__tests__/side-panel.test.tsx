import { render, screen, fireEvent } from "@testing-library/react";

jest.mock("gsap", () => {
  const tweenLike = { kill: jest.fn(), pause: jest.fn(), resume: jest.fn() };
  return {
    __esModule: true,
    default: {
      from: jest.fn(),
      fromTo: jest.fn(),
      to: jest.fn(() => tweenLike),
      set: jest.fn(),
      timeline: jest.fn(() => ({
        ...tweenLike,
        to: jest.fn(() => tweenLike),
        from: jest.fn(() => tweenLike),
        fromTo: jest.fn(() => tweenLike),
      })),
      context: jest.fn((fn: () => void) => {
        if (typeof fn === "function") fn();
        return { revert: jest.fn() };
      }),
    },
  };
});

import { SidePanel } from "../side-panel";

describe("SidePanel", () => {
  it("renders children when open", () => {
    render(
      <SidePanel open onClose={() => {}}>
        <span data-testid="child">body</span>
      </SidePanel>,
    );
    expect(screen.getByTestId("child")).toBeInTheDocument();
  });

  it("renders nothing when closed", () => {
    render(
      <SidePanel open={false} onClose={() => {}}>
        <span data-testid="child">body</span>
      </SidePanel>,
    );
    expect(screen.queryByTestId("child")).toBeNull();
  });

  it("invokes onClose when close button clicked", () => {
    let closed = false;
    render(
      <SidePanel open onClose={() => { closed = true; }}>
        <span>body</span>
      </SidePanel>,
    );
    const btn = screen.getByRole("button", { name: /close/i });
    fireEvent.click(btn);
    expect(closed).toBe(true);
  });

  it("invokes onClose on Escape key", () => {
    let closed = false;
    render(
      <SidePanel open onClose={() => { closed = true; }}>
        <span>body</span>
      </SidePanel>,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(closed).toBe(true);
  });

  it("shows the backdrop by default and clicking it closes", () => {
    let closed = false;
    render(
      <SidePanel open onClose={() => { closed = true; }}>
        <span>body</span>
      </SidePanel>,
    );
    const backdrop = screen.getByLabelText(/dismiss/i);
    expect(backdrop).toBeInTheDocument();
    fireEvent.click(backdrop);
    expect(closed).toBe(true);
  });

  it("hides the backdrop when showBackdrop=false", () => {
    render(
      <SidePanel open onClose={() => {}} showBackdrop={false}>
        <span>body</span>
      </SidePanel>,
    );
    expect(screen.queryByLabelText(/dismiss/i)).toBeNull();
  });

  it("hides the default close button when showCloseButton=false", () => {
    render(
      <SidePanel open onClose={() => {}} showCloseButton={false}>
        <span>body</span>
      </SidePanel>,
    );
    expect(screen.queryByRole("button", { name: /close/i })).toBeNull();
  });
});
