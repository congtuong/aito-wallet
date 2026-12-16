import { beforeEach, describe, expect, jest, test } from "bun:test";
import { render, screen, within } from "@testing-library/react";

import { FinanceSnapshot } from "@/components/finance/FinanceSnapshot";
import { memberApi, reportApi } from "@/lib/api";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    locale: "en",
    t: (key: string, vars?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        "finance.snapshot.yourMoney": "Your money",
        "finance.snapshot.groupMoney": "Group money",
        "finance.snapshot.recordsTitle": "Records",
        "finance.snapshot.review": "Review",
        "finance.snapshot.loadError": "Could not load the money summary.",
        "finance.summary.youOwe": "You owe",
        "finance.summary.youAreOwed": "You are owed",
        "finance.summary.pendingOutgoing": "Payments to settle",
        "finance.overview.tiles.spend": "Total spent",
        "finance.overview.tiles.collected": "Money paid in",
        "finance.overview.tiles.outstanding": "Still owed",
        "finance.overview.tiles.pending": "Awaiting approval",
        "finance.overview.tiles.pendingHint": "{{amount}} pending",
        "finance.overview.flowTitle": "Money in and out",
        "finance.overview.flowHelp": "Monthly totals",
        "finance.overview.flowCollected": "Collected",
        "finance.overview.flowSpend": "Spent",
        "finance.overview.flowEmpty": "No money moved yet.",
        "finance.actions.settle": "Settle up",
        "app.error.retry": "Try again",
      };
      if (key === "finance.overview.tiles.pendingHint") {
        return `${vars?.amount} pending`;
      }
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("@/lib/api", () => ({
  formatVnd: (value: number) => `${value} VND`,
  reportApi: { summary: jest.fn(), monthly: jest.fn() },
  memberApi: { listAll: jest.fn() },
}));

const summaryMock = reportApi.summary as jest.Mock;
const monthlyMock = reportApi.monthly as jest.Mock;
const membersMock = memberApi.listAll as jest.Mock;

const EMPTY_SUMMARY = {
  total_payments: 0,
  total_cash_outs: 0,
  total_transfers: 0,
  pending_cash_outs_count: 0,
  pending_cash_outs_amount: 0,
  by_category: [],
};

function renderSnapshot(overrides: {
  currentMemberId?: string | null;
  pairs?: NetDebtPair[] | null;
  batches?: SettlementBatchResponse[] | null;
  settlementsFailed?: boolean;
} = {}) {
  return render(
    <FinanceSnapshot
      tenantId="tenant-1"
      currentMemberId={
        overrides.currentMemberId === undefined
          ? "me"
          : overrides.currentMemberId
      }
      pairs={overrides.pairs === undefined ? [] : overrides.pairs}
      batches={overrides.batches === undefined ? [] : overrides.batches}
      settlementsFailed={overrides.settlementsFailed ?? false}
      onRefreshSettlements={jest.fn()}
      onOpenSettle={jest.fn()}
      onOpenExpenses={jest.fn()}
    />,
  );
}

function row(label: string) {
  return screen.getByText(label).closest("div") as HTMLElement;
}

describe("FinanceSnapshot", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    summaryMock.mockResolvedValue(EMPTY_SUMMARY);
    monthlyMock.mockResolvedValue([]);
    membersMock.mockResolvedValue([]);
  });

  test("top-up credit is collected money, not a debt someone owes you", async () => {
    summaryMock.mockResolvedValue({
      ...EMPTY_SUMMARY,
      total_payments: 500000,
    });
    renderSnapshot();

    expect(await screen.findByText("500000 VND")).toBeInTheDocument();
    expect(within(row("You are owed")).getByText("0 VND")).toBeInTheDocument();
    expect(within(row("You owe")).getByText("0 VND")).toBeInTheDocument();
    expect(within(row("Money paid in")).getByText("500000 VND")).toBeInTheDocument();
  });

  test("unresolved member identity shows a dash, not zero", async () => {
    renderSnapshot({ currentMemberId: null, pairs: null, batches: null });

    expect(await screen.findByText("Total spent")).toBeInTheDocument();
    expect(within(row("You owe")).getByText("—")).toBeInTheDocument();
    expect(within(row("You are owed")).getByText("—")).toBeInTheDocument();
    expect(within(row("You owe")).queryByText("0 VND")).not.toBeInTheDocument();
    expect(
      within(row("You are owed")).queryByText("0 VND"),
    ).not.toBeInTheDocument();
  });

  test("offset debts and approvals read from the full ledger", async () => {
    summaryMock.mockResolvedValue({
      ...EMPTY_SUMMARY,
      total_cash_outs: 16750000,
      total_payments: 12800000,
      pending_cash_outs_count: 3,
      pending_cash_outs_amount: 780000,
    });
    membersMock.mockResolvedValue([
      { id: "a", name: "A", remaining_debt: 700000 },
      { id: "b", name: "B", remaining_debt: 710000 },
    ]);
    renderSnapshot({
      pairs: [
        { from_member_id: "me", to_member_id: "a", net_amount: 300000 },
        { from_member_id: "b", to_member_id: "me", net_amount: 100000 },
      ] as NetDebtPair[],
      batches: [
        { id: "s1", status: "pending", from_member_id: "me" },
        { id: "s2", status: "pending", from_member_id: "b" },
        { id: "s3", status: "paid", from_member_id: "me" },
      ] as SettlementBatchResponse[],
    });

    expect(await screen.findByText("16750000 VND")).toBeInTheDocument();
    expect(within(row("You owe")).getByText("300000 VND")).toBeInTheDocument();
    expect(
      within(row("You are owed")).getByText("100000 VND"),
    ).toBeInTheDocument();
    expect(
      within(row("Still owed")).getByText("1410000 VND"),
    ).toBeInTheDocument();
    expect(screen.getByText(/Awaiting approval: 3/)).toBeInTheDocument();
    expect(screen.getByText(/780000 VND pending/)).toBeInTheDocument();
    expect(screen.getByText(/Payments to settle: 1/)).toBeInTheDocument();
  });

  test("keeps a fulfilled debt balance when settlement batches fail", async () => {
    renderSnapshot({
      pairs: [
        { from_member_id: "me", to_member_id: "a", net_amount: 300000 },
      ] as NetDebtPair[],
      batches: null,
      settlementsFailed: true,
    });

    expect(
      await screen.findByText("Could not load the money summary."),
    ).toBeInTheDocument();
    expect(within(row("You owe")).getByText("300000 VND")).toBeInTheDocument();
    expect(within(row("You are owed")).getByText("0 VND")).toBeInTheDocument();
    expect(screen.queryByText(/Payments to settle/)).not.toBeInTheDocument();
  });
});
