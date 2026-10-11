import { describe, expect, it } from "bun:test";
import { render } from "@testing-library/react";

import { MemberRowSkeleton } from "@/components/members/MemberRowSkeleton";

describe("<MemberRowSkeleton>", () => {
  it("renders the default 5 desktop + mobile rows", () => {
    const { getAllByTestId, getByTestId } = render(<MemberRowSkeleton />);
    expect(getByTestId("member-row-skeleton-table")).toBeTruthy();
    expect(getByTestId("member-row-skeleton-cards")).toBeTruthy();
    // 5 placeholder rows in each surface by default.
    expect(
      getAllByTestId("member-row-skeleton-table")[0].children.length,
    ).toBe(5);
  });

  it("respects the rows prop", () => {
    const { getAllByTestId } = render(<MemberRowSkeleton rows={3} />);
    expect(
      getAllByTestId("member-row-skeleton-table")[0].children.length,
    ).toBe(3);
  });
});