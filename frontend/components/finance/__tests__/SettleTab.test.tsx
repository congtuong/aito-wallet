import { describe, expect, jest, test } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import type { MemberResponse } from "@/components/members/types/member";
import type { NetDebtPair } from "@/components/members/types/settlement";

jest.mock("@/components/members/context/locale-context", () => {
  const dict: Record<string, string> = {
    "settle.title": "Settle",
    "settle.subtitle": "Settle subtitle",
    "settle.loadError": "Could not load settlement data.",
    "settle.balancesUnavailable": "Balances could not be loaded.",
    "settle.batchesUnavailable": "Settlement batches could not be loaded.",
    "app.error.retry": "Try again",
    "settle.panel.youOwe": "You owe",
    "settle.panel.youOweSubtitle": "You owe subtitle",
    "settle.panel.youOweEmpty": "Nothing to pay",
    "settle.panel.youOweEmptyBody": "You are fully settled with everyone.",
    "settle.panel.owedToYou": "Owed to you",
    "settle.panel.owedToYouSubtitle": "Owed to you subtitle",
    "settle.panel.owedToYouEmpty": "No one owes you",
    "settle.panel.owedToYouEmptyBody": "When the group owes you, it shows here.",
    "settle.panel.netDebt": "Net debt",
    "settlement.tab.empty": "No settlement batches.",
    "settlement.tab.emptyBody": "Create one from the simplified debts list above.",
    "debts.unknown": "Unknown",
    "debts.settleAll.settleBtn": "Settle",
    "debts.simplified.settleBtn": "Settle",
  };
  return {
    useLocale: () => ({
      locale: "en",
      t: (key: string) => dict[key] ?? key,
    }),
  };
});

jest.mock("@/lib/api", () => ({
  formatVnd: (value: number) => `${value} VND`,
  settlementApi: { bulkCreate: jest.fn() },
}));

jest.mock("sonner", () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

jest.mock("@/components/finance/parts/SettleSettlementDialog", () => ({
  SettleSettlementDialog: () => null,
}));

import { SettleTab } from "../SettleTab";

const MEMBER = {
  id: "me",
  tenant_id: "tenant-1",
  name: "Alice",
  role: "owner",
} as unknown as MemberResponse;

const PAIR = {
  from_member_id: "me",
  to_member_id: "other",
  from_member_name: "Alice",
  to_member_name: "Bob",
  net_amount: 300000,
} as NetDebtPair;

describe("SettleTab", () => {
  test("shows an unavailable balance state instead of empty debt states", () => {
    const onRefresh = jest.fn();
    render(
      <SettleTab
        tenantId="tenant-1"
        members={[MEMBER]}
        currentMember={MEMBER}
        pairs={null}
        batches={[]}
        loading={false}
        failed
        onRefreshSettlements={onRefresh}
      />,
    );

    expect(
      screen.getByText("Could not load settlement data."),
    ).toBeInTheDocument();
    expect(screen.getByText("Balances could not be loaded.")).toBeInTheDocument();
    expect(screen.queryByText("Nothing to pay")).not.toBeInTheDocument();
    expect(screen.queryByText("No one owes you")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  test("keeps a fulfilled debt balance visible when batches fail", () => {
    render(
      <SettleTab
        tenantId="tenant-1"
        members={[MEMBER]}
        currentMember={MEMBER}
        pairs={[PAIR]}
        batches={null}
        loading={false}
        failed
        onRefreshSettlements={jest.fn()}
      />,
    );

    expect(screen.getByText("Bob")).toBeInTheDocument();
    expect(screen.getAllByText("300000 VND").length).toBeGreaterThan(0);
    expect(
      screen.getByText("Settlement batches could not be loaded."),
    ).toBeInTheDocument();
    expect(screen.queryByText("No settlement batches.")).not.toBeInTheDocument();
  });
});
