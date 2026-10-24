import { render, screen } from "@testing-library/react";

import { Card } from "../card";

describe("Card", () => {
  it("renders default variant as a div with rounded border + bg-card", () => {
    render(<Card data-testid="card">body</Card>);
    const card = screen.getByTestId("card");
    expect(card).toHaveClass("bg-card");
    // The radius comes from the design system's scale, so assert that the
    // card is rounded rather than pinning one value.
    expect(card.className).toMatch(/rounded-/);
  });

  it("accepts variant=glass with backdrop-blur", () => {
    render(<Card data-testid="card" variant="glass">body</Card>);
    const card = screen.getByTestId("card");
    expect(card.className).toMatch(/backdrop-blur/);
  });

  it("accepts variant=elevated with shadow-lg", () => {
    render(<Card data-testid="card" variant="elevated">body</Card>);
    const card = screen.getByTestId("card");
    expect(card.className).toContain("shadow-lg");
  });

  it("accepts variant=glow-primary with shadow-glow-primary", () => {
    render(<Card data-testid="card" variant="glow-primary">body</Card>);
    const card = screen.getByTestId("card");
    expect(card.className).toContain("shadow-glow-primary");
  });

  it("accepts variant=glow-accent with shadow-glow-accent", () => {
    render(<Card data-testid="card" variant="glow-accent">body</Card>);
    const card = screen.getByTestId("card");
    expect(card.className).toContain("shadow-glow-accent");
  });
});
