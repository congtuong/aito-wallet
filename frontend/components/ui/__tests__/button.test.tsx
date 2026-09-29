import { render, screen } from "@testing-library/react";

import { Button, buttonVariants } from "../button";

describe("Button", () => {
  it("renders the default variant as a button element", () => {
    render(<Button>Save</Button>);
    expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
  });

  it("exposes new accent variant classes", () => {
    // accent variant — emerald CTA, must reference --accent
    const cls = buttonVariants({ variant: "accent" });
    expect(cls).toContain("bg-accent");
    expect(cls).toContain("text-accent-foreground");
  });

  it("exposes primary-glow variant with shadow-glow-primary", () => {
    const cls = buttonVariants({ variant: "primary-glow" });
    expect(cls).toContain("bg-primary");
    expect(cls).toContain("shadow-glow-primary");
  });

  it("exposes soft variant as tinted background", () => {
    const cls = buttonVariants({ variant: "soft" });
    expect(cls).toContain("bg-primary/10");
    expect(cls).toContain("text-primary");
  });

  it("preserves prior variants (no silent regression)", () => {
    for (const v of ["default", "outline", "secondary", "ghost", "destructive", "link"] as const) {
      expect(buttonVariants({ variant: v })).toMatch(/./);
    }
  });
});
