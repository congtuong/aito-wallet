import { describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import { MemberEmptyState } from "@/components/members/MemberEmptyState";

describe("<MemberEmptyState>", () => {
  it("renders the add-member CTA for the no-members variant", () => {
    const { container } = render(
      <MemberEmptyState variant="no-members" tenantId="t1" />,
    );
    const link = container.querySelector('a[href="/t/t1/members/new"]');
    expect(link).not.toBeNull();
  });

  it("renders the view-archived button for the all-archived variant", () => {
    const onViewArchived = jest.fn();
    render(
      <MemberEmptyState
        variant="all-archived"
        tenantId="t1"
        onViewArchived={onViewArchived}
      />,
    );
    const button = screen.getByTestId("view-archived-button");
    fireEvent.click(button);
    expect(onViewArchived).toHaveBeenCalled();
  });

  it("renders the clear-filter CTA when a filter is active", () => {
    const onClear = jest.fn();
    render(
      <MemberEmptyState
        variant="no-matches"
        tenantId="t1"
        hasActiveFilter
        onClearFilter={onClear}
      />,
    );
    const button = screen.getByTestId("clear-filter-button");
    fireEvent.click(button);
    expect(onClear).toHaveBeenCalled();
  });

  it("falls back to the search copy when no filter is active", () => {
    render(
      <MemberEmptyState variant="no-matches" tenantId="t1" />,
    );
    // The clear CTA only appears when hasActiveFilter is true.
    expect(screen.queryByTestId("clear-filter-button")).toBeNull();
  });
});