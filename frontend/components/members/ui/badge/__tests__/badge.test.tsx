import { render, screen } from "@testing-library/react";

import { Badge, badgeVariants } from "../badge";

describe("Badge", () => {
  it("renders default variant text", () => {
    render(<Badge>Active</Badge>);
    expect(screen.getByText("Active")).toBeInTheDocument();
  });

  it("exposes success variant (emerald-tinted)", () => {
    const cls = badgeVariants({ variant: "success" });
    expect(cls).toContain("bg-accent/15");
    expect(cls).toContain("text-accent");
  });

  it("exposes warning variant (amber-OKLCH)", () => {
    const cls = badgeVariants({ variant: "warning" });
    // Tailwind emits oklch with underscores between channels.
    expect(cls).toMatch(/oklch\(0\.[0-9]+_[0-9.]+_(7[0-9]|8[0-5])\)/);
  });

  it("exposes info variant (primary tint)", () => {
    const cls = badgeVariants({ variant: "info" });
    expect(cls).toContain("bg-primary/10");
    expect(cls).toContain("text-primary");
  });

  it("preserves prior variants", () => {
    for (const v of ["default", "secondary", "destructive", "outline"] as const) {
      expect(badgeVariants({ variant: v })).toMatch(/./);
    }
  });
});
