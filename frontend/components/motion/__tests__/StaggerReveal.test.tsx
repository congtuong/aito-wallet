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

// motion-craft §8: items visible by default. No opacity:0 base style.
describe("StaggerReveal (reveal-safe)", () => {
  it("renders all children with no opacity:0 base", () => {
    const { StaggerReveal } = require("../StaggerReveal");
    render(
      <StaggerReveal>
        <div data-testid="i1">1</div>
        <div data-testid="i2">2</div>
        <div data-testid="i3">3</div>
      </StaggerReveal>,
    );
    for (const id of ["i1", "i2", "i3"]) {
      const el = screen.getByTestId(id);
      // The element exists in DOM; motion-craft §8 forbids setting opacity:0
      // as a base style — it should be the natural value (1 / unset).
      const opacity = (el as HTMLElement).style.opacity;
      expect(opacity === "" || opacity === "1").toBe(true);
    }
  });

  it("respects custom selector", () => {
    const { StaggerReveal } = require("../StaggerReveal");
    render(
      <StaggerReveal selector=":scope > [data-card]">
        <span data-card>A</span>
        <span data-card>B</span>
      </StaggerReveal>,
    );
    expect(screen.getByText("A")).toBeInTheDocument();
    expect(screen.getByText("B")).toBeInTheDocument();
  });
});
