import { describe, expect, it, mock } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import type { TransferResponse } from "@/components/transactions/types/transfer";

import { PortalHome } from "./PortalHome";

const ME = "me";
const THEM = "them";

const pair = {
  from_member_id: ME,
  to_member_id: THEM,
  from_member_name: "Me",
  to_member_name: "Them",
  net_amount: 50_000,
};

function transfer(overrides: Partial<TransferResponse>): TransferResponse {
  return {
    id: "transfer-1",
    tenant_id: "tenant-1",
    from_member_id: ME,
    to_member_id: THEM,
    amount: 50_000,
    paid_amount: 0,
    remaining_amount: 50_000,
    created_by: ME,
    status: "pending",
    settlement_method: "manual",
    created_at: "2026-11-01T00:00:00Z",
    ...overrides,
  };
}

const base = {
  memberId: ME,
  debtsReady: true,
  transfersReady: true,
  simplified: [pair],
  transfers: [
    transfer({ id: "old", cash_out_id: "old-exp", status: "pending" }),
  ],
  expenseTitles: { "old-exp": "Old court" },
  pendingApprovals: 0,
  onOpenSettle: () => {},
  onOpenExpenses: () => {},
  onOpenExpense: () => {},
  onRetry: () => {},
};

describe("<PortalHome>", () => {
  it("expands the creditor row into the charges behind the debt", () => {
    const onOpenSettle = mock(() => {});
    const onOpenExpense = mock(() => {});

    render(
      <PortalHome
        {...base}
        onOpenSettle={onOpenSettle}
        onOpenExpense={onOpenExpense}
      />,
    );

    expect(screen.getByText("Them")).toBeTruthy();
    fireEvent.click(screen.getByText("Them"));
    fireEvent.click(screen.getByText("Old court"));
    expect(onOpenExpense).toHaveBeenCalledWith("old-exp");

    fireEvent.click(screen.getByText("share.portal.finance.pay"));
    expect(onOpenSettle).toHaveBeenCalledTimes(1);
  });

  it("keeps an old unpaid charge behind three newer paid ones", () => {
    const newerPaid = [1, 2, 3].map((index) =>
      transfer({
        id: `new-${index}`,
        cash_out_id: `new-${index}`,
        status: "completed",
        remaining_amount: 0,
        created_at: `2026-11-0${index}T00:00:00Z`,
      }),
    );

    render(
      <PortalHome
        {...base}
        transfers={[base.transfers[0], ...newerPaid]}
        expenseTitles={{
          "old-exp": "Old court",
          "new-1": "New court 1",
          "new-2": "New court 2",
          "new-3": "New court 3",
        }}
      />,
    );

    fireEvent.click(screen.getByText("Them"));
    expect(screen.getByText("Old court")).toBeTruthy();
    expect(screen.queryByText("New court 1")).toBeNull();
    expect(screen.queryByText("New court 2")).toBeNull();
    expect(screen.queryByText("New court 3")).toBeNull();
  });

  it("shows a retry instead of an empty breakdown when details fail", () => {
    const onRetry = mock(() => {});

    render(
      <PortalHome
        {...base}
        transfersReady={false}
        transfers={[]}
        onRetry={onRetry}
      />,
    );

    fireEvent.click(screen.getByText("Them"));
    expect(
      screen.getByText("share.portal.home.detailsUnavailable"),
    ).toBeTruthy();
    expect(screen.queryByText("share.portal.home.noItems")).toBeNull();
    expect(screen.getByText("share.portal.finance.pay")).toBeTruthy();

    fireEvent.click(screen.getByText("share.portal.home.retry"));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("surfaces pending approvals without a chart", () => {
    const onOpenExpenses = mock(() => {});

    render(
      <PortalHome
        {...base}
        simplified={[]}
        transfers={[]}
        pendingApprovals={2}
        onOpenExpenses={onOpenExpenses}
      />,
    );

    expect(
      screen.getByText(/share\.portal\.pendingApprovals/),
    ).toBeTruthy();
    fireEvent.click(screen.getByText(/share\.portal\.pendingApprovals/));
    expect(onOpenExpenses).toHaveBeenCalledTimes(1);
  });

  it("shows what to pay and what to receive when the net is zero", () => {
    render(
      <PortalHome
        {...base}
        transfers={[]}
        simplified={[
          {
            from_member_id: ME,
            to_member_id: THEM,
            from_member_name: "Me",
            to_member_name: "Them",
            net_amount: 100_000,
          },
          {
            from_member_id: "other",
            to_member_id: ME,
            from_member_name: "Other",
            to_member_name: "Me",
            net_amount: 100_000,
          },
        ]}
      />,
    );

    expect(screen.getByText("share.portal.home.toPay")).toBeTruthy();
    expect(screen.getByText(/share\.portal\.home\.toReceive/)).toBeTruthy();
    expect(screen.queryByText("share.portal.settled")).toBeNull();
  });

  it("never claims settled when the balance request failed", () => {
    const onRetry = mock(() => {});

    render(
      <PortalHome
        {...base}
        debtsReady={false}
        transfersReady={true}
        simplified={[]}
        transfers={[]}
        onRetry={onRetry}
      />,
    );

    expect(
      screen.getByText("share.portal.home.debtsUnavailable"),
    ).toBeTruthy();
    expect(screen.queryByText("share.portal.settled")).toBeNull();

    fireEvent.click(screen.getByText("share.portal.home.retry"));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
