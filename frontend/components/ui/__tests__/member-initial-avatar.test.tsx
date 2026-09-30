import { render, screen } from "@testing-library/react";

import { MemberInitialAvatar } from "../member-initial-avatar";

describe("MemberInitialAvatar", () => {
  it("renders the uppercase first character of the name", () => {
    render(<MemberInitialAvatar name="alice" />);
    expect(screen.getByText("A")).toBeInTheDocument();
  });

  it("preserves the original case when the first char is already uppercase", () => {
    render(<MemberInitialAvatar name="Bob" />);
    expect(screen.getByText("B")).toBeInTheDocument();
  });

  it("falls back to ? when the name is empty or whitespace", () => {
    const { rerender } = render(<MemberInitialAvatar name="" />);
    expect(screen.getByText("?")).toBeInTheDocument();
    rerender(<MemberInitialAvatar name="   " />);
    expect(screen.getAllByText("?")).toHaveLength(1);
    rerender(<MemberInitialAvatar name={null} />);
    expect(screen.getByText("?")).toBeInTheDocument();
  });

  it("applies the matching size class for each variant", () => {
    const { rerender, container } = render(
      <MemberInitialAvatar name="A" size="sm" />,
    );
    expect(container.firstChild).toHaveClass("h-8");

    rerender(<MemberInitialAvatar name="A" size="md" />);
    expect(container.firstChild).toHaveClass("h-10");

    rerender(<MemberInitialAvatar name="A" size="lg" />);
    expect(container.firstChild).toHaveClass("h-12");
  });

  it("merges a custom className", () => {
    const { container } = render(
      <MemberInitialAvatar name="A" className="ring-2 ring-primary" />,
    );
    expect(container.firstChild).toHaveClass("ring-2");
  });
});
