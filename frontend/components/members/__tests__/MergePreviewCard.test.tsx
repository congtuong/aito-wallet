import { describe, it, expect } from "bun:test";
import { render, screen } from "@testing-library/react";
import { MergePreviewCard } from "../MergePreviewCard";
import type { MergePreview } from "@/lib/types";

const basePreview: MergePreview = {
  absorbed_count: {
    transfers_in: 3,
    transfers_out: 1,
    transfers_created: 0,
    event_votes: 2,
    events_created: 0,
    events_host_paid: 1,
    cash_outs_paid: 0,
    cash_outs_participated: 4,
    settlements_in: 2,
    settlements_out: 0,
    notifications: 5,
    activity_log: 7,
  },
  balance_delta: 150000,
  ghost_link_will_absorb: true,
  warnings: [
    "absorbed has active PIN; survivor does not — survivor inherits",
    "these members have no transactions in common",
  ],
};

describe("MergePreviewCard", () => {
  it("renders the balance delta with currency formatting", () => {
    render(<MergePreviewCard preview={basePreview} />);
    expect(screen.getByTestId("merge-balance-delta")).toBeInTheDocument();
    // vi-VN locale may produce either "150.000 ₫" or "150,000 VND" depending on
    // test runtime ICU availability; assert only on the digit grouping.
    expect(screen.getByTestId("merge-balance-delta").textContent).toMatch(
      /150[.,]000/,
    );
  });

  it("renders counts for each FK table that has a non-zero count", () => {
    render(<MergePreviewCard preview={basePreview} />);

    expect(screen.getByTestId("merge-count-transfers_in")).toHaveTextContent(
      "3",
    );
    expect(screen.getByTestId("merge-count-event_votes")).toHaveTextContent(
      "2",
    );
    expect(screen.getByTestId("merge-count-cash_outs_participated")).toHaveTextContent(
      "4",
    );
    expect(
      screen.getByTestId("merge-count-notifications"),
    ).toHaveTextContent("5");
  });

  it("renders all warnings from the preview", () => {
    render(<MergePreviewCard preview={basePreview} />);
    expect(
      screen.getByText(
        /absorbed has active PIN; survivor does not — survivor inherits/,
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/these members have no transactions in common/),
    ).toBeInTheDocument();
  });

  it("renders the ghost-link warning indicator when ghost_link_will_absorb is true", () => {
    render(<MergePreviewCard preview={basePreview} />);
    expect(screen.getByTestId("merge-ghost-warning")).toBeInTheDocument();
  });

  it("does not render the ghost-link warning when ghost_link_will_absorb is false", () => {
    render(
      <MergePreviewCard
        preview={{ ...basePreview, ghost_link_will_absorb: false }}
      />,
    );
    expect(screen.queryByTestId("merge-ghost-warning")).not.toBeInTheDocument();
  });
});