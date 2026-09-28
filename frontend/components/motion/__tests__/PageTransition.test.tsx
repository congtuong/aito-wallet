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

// Reveal-safe base state — JS-disabled users see content immediately.
describe("PageTransition (motion-craft §8 reveal-safe)", () => {
  it("renders children without animation when JS is available", () => {
    // Content must be in the DOM before any gsap.fromTo runs.
    const { PageTransition } = require("../PageTransition");
    render(
      <PageTransition>
        <div data-testid="child">hello</div>
      </PageTransition>,
    );
    expect(screen.getByTestId("child")).toBeInTheDocument();
  });

  it("renders children without modification under reduced motion", () => {
    // Stub matchMedia before import so hook reads reduce=true.
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = ((query: string) =>
      ({
        matches: query.includes("reduce"),
        media: query,
        addEventListener: () => {},
        removeEventListener: () => {},
        addListener: () => {},
        removeListener: () => {},
        onchange: null,
        dispatchEvent: () => false,
      }) as unknown as MediaQueryList) as typeof window.matchMedia;
    try {
      const { PageTransition } = require("../PageTransition");
      render(
        <PageTransition>
          <span data-testid="child">reduced</span>
        </PageTransition>,
      );
      expect(screen.getByTestId("child").textContent).toBe("reduced");
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });
});
