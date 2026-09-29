import { describe, it, expect } from "bun:test";
import { render, screen } from "@testing-library/react";

describe("smoke", () => {
  it("basic div render", () => {
    render(<div data-testid="hello">hi</div>);
    expect(screen.getByTestId("hello")).toBeInTheDocument();
  });
});
