import { render, screen } from "@testing-library/react";

jest.mock("gsap", () => {
  const tweenLike = { kill: jest.fn(), pause: jest.fn(), resume: jest.fn() };
  return {
    __esModule: true,
    default: {
      from: jest.fn(),
      fromTo: jest.fn(),
      to: jest.fn(() => tweenLike),
      set: jest.fn(),
      timeline: jest.fn(() => ({ ...tweenLike, to: jest.fn(() => tweenLike), from: jest.fn(() => tweenLike), fromTo: jest.fn(() => tweenLike) })),
      context: jest.fn((fn: any) => { if (typeof fn === "function") fn({}); return { revert: jest.fn() }; }),
    },
  };
});

// TabTransition must keep DOM mounted across tab switches via <Activity>.
describe("TabTransition (Activity-wrapped)", () => {
  it("renders the active tab content", () => {
    const { TabTransition } = require("../TabTransition");
    render(
      <TabTransition tabKey="expenses" direction="forward">
        <span>expenses view</span>
      </TabTransition>,
    );
    expect(screen.getByText("expenses view")).toBeInTheDocument();
  });

  it("different tabKey swaps key but keeps Activity visible", () => {
    const { TabTransition } = require("../TabTransition");
    const { rerender } = render(
      <TabTransition tabKey="expenses" direction="forward">
        <span>expenses view</span>
      </TabTransition>,
    );
    rerender(
      <TabTransition tabKey="transfers" direction="forward">
        <span>transfers view</span>
      </TabTransition>,
    );
    expect(screen.getByText("transfers view")).toBeInTheDocument();
  });
});
