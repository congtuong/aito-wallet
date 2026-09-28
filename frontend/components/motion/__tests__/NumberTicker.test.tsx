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

// motion-craft §8: text content visible immediately (no-JS visibility).
describe("NumberTicker", () => {
  it("renders formatted value immediately on mount", () => {
    const { NumberTicker } = require("../NumberTicker");
    render(<NumberTicker value={12345} format={(n) => n.toLocaleString("vi-VN")} />);
    // Either initial or first frame; vi-VN uses '.' as thousands separator
    expect(screen.getByText(/12\.345/)).toBeInTheDocument();
  });

  it("uses tabular-nums class for stable layout", () => {
    const { NumberTicker } = require("../NumberTicker");
    render(<NumberTicker value={0} />);
    const span = document.querySelector("span.tabular-nums");
    expect(span).toBeTruthy();
  });
});
