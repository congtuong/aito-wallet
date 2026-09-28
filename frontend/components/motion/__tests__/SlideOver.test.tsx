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
      timeline: jest.fn(() => ({ ...tweenLike, to: jest.fn(() => tweenLike), from: jest.fn(() => tweenLike), fromTo: jest.fn(() => tweenLike) })),
      context: jest.fn((fn: any) => { if (typeof fn === "function") fn({}); return { revert: jest.fn() }; }),
    },
  };
});

// SlideOver renders backdrop + panel only when open=true.
describe("SlideOver", () => {
  it("renders panel when open", () => {
    const { SlideOver } = require("../SlideOver");
    render(
      <SlideOver open onClose={() => {}}>
        <span data-testid="panel-body">panel</span>
      </SlideOver>,
    );
    expect(screen.getByTestId("panel-body")).toBeInTheDocument();
  });

  it("renders nothing when closed", () => {
    const { SlideOver } = require("../SlideOver");
    render(
      <SlideOver open={false} onClose={() => {}}>
        <span data-testid="panel-body">panel</span>
      </SlideOver>,
    );
    expect(screen.queryByTestId("panel-body")).toBeNull();
  });

  it("invokes onClose when backdrop clicked", () => {
    let closed = false;
    const { SlideOver } = require("../SlideOver");
    const { container } = render(
      <SlideOver open onClose={() => { closed = true; }}>
        <span>body</span>
      </SlideOver>,
    );
    const backdrop = container.querySelector('[aria-hidden="true"]');
    expect(backdrop).toBeTruthy();
    fireEvent.click(backdrop!);
    expect(closed).toBe(true);
  });
});
