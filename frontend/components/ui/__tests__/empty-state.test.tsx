import { render, screen } from "@testing-library/react";

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href }: { children: React.ReactNode; href: string }) => (
    <a href={href}>{children}</a>
  ),
}));

describe("EmptyState", () => {
  it("renders title + body + primary CTA", () => {
    const { EmptyState } = require("../empty-state");
    render(
      <EmptyState
        title="No expenses yet"
        body="Add your first expense to get started"
        primaryCta={{ label: "Add expense", href: "/finance/new" }}
        secondaryCta={{ label: "Invite member", href: "/members" }}
      />,
    );
    expect(screen.getByText("No expenses yet")).toBeInTheDocument();
    expect(screen.getByText("Add your first expense to get started")).toBeInTheDocument();
    expect(screen.getByText("Add expense")).toBeInTheDocument();
    expect(screen.getByText("Invite member")).toBeInTheDocument();
  });

  it("renders nothing extra when no CTAs provided", () => {
    const { EmptyState } = require("../empty-state");
    render(<EmptyState title="Quiet here" />);
    expect(screen.getByText("Quiet here")).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
