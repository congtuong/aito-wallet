import { describe, expect, it, mock } from "bun:test";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { paymentApi, settlementApi } from "@/lib/api";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import type { TransferResponse } from "@/components/transactions/types/transfer";

import { PortalFinance } from "./PortalFinance";

const member = {
  id: "member-me",
  tenant_id: "tenant-1",
  user_id: "user-1",
  name: "Me",
  role: "member",
};

const owed: NetDebtPair = {
  from_member_id: "member-me",
  to_member_id: "member-them",
  from_member_name: "Me",
  to_member_name: "Them",
  net_amount: 100_000,
};

const receivable: NetDebtPair = {
  from_member_id: "member-them",
  to_member_id: "member-me",
  from_member_name: "Them",
  to_member_name: "Me",
  net_amount: 100_000,
};

function transfer(
  overrides: Partial<TransferResponse> = {},
): TransferResponse {
  return {
    id: "transfer-1",
    tenant_id: "tenant-1",
    from_member_id: "member-them",
    to_member_id: "member-me",
    amount: 50_000,
    paid_amount: 0,
    remaining_amount: 50_000,
    created_by: "member-them",
    status: "progressing",
    settlement_method: "manual",
    created_at: "2026-11-20T00:00:00Z",
    ...overrides,
  };
}

function batch(amount = 100_000): SettlementBatchResponse {
  return {
    id: "batch-1",
    tenant_id: "tenant-1",
    from_member_id: "member-them",
    to_member_id: "member-me",
    total_amount: amount,
    paid_amount: 0,
    remaining_amount: amount,
    transfer_count: 1,
    status: "pending",
    bank_config_id: null,
    paid_at: null,
    created_by: "member-them",
    transfer_ids: ["transfer-1"],
    from_member_name: "Them",
    to_member_name: "Me",
  };
}

function renderFinance(props: {
  simplified: NetDebtPair[];
  transfers: TransferResponse[];
  debtsReady?: boolean;
  transfersReady?: boolean;
}) {
  return render(
    <PortalFinance
      tenantId="tenant-1"
      member={member}
      debtsReady={props.debtsReady ?? true}
      transfersReady={props.transfersReady ?? true}
      simplified={props.simplified}
      transfers={props.transfers}
      refreshKey={0}
      onChanged={() => {}}
      onRetry={() => {}}
    />,
  );
}

describe("<PortalFinance>", () => {
  it("separates what the member owes from what they will receive", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;

    renderFinance({ simplified: [owed, receivable], transfers: [] });

    await waitFor(() => {
      expect(screen.getByText("share.portal.finance.oweTitle")).toBeTruthy();
    });
    expect(screen.getByText("share.portal.finance.receiveTitle")).toBeTruthy();
    expect(screen.getAllByText("Them").length).toBeGreaterThan(0);
  });

  it("offers only the net pay action for a reciprocal pair", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;

    renderFinance({
      simplified: [{ ...owed, net_amount: 20_000 }],
      transfers: [
        transfer({
          id: "out-1",
          from_member_id: "member-me",
          to_member_id: "member-them",
          created_by: "member-me",
          amount: 100_000,
          remaining_amount: 100_000,
          status: "pending",
        }),
        transfer({
          id: "in-1",
          amount: 80_000,
          remaining_amount: 80_000,
          status: "pending",
        }),
      ],
    });

    await waitFor(() => {
      expect(screen.getByText("share.portal.finance.pay")).toBeTruthy();
    });
    expect(screen.queryByText("share.portal.ivePaid")).toBeNull();
  });

  it("never claims settled when the balance request failed", () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;

    renderFinance({ simplified: [], transfers: [], debtsReady: false });

    expect(
      screen.getByText("share.portal.home.debtsUnavailable"),
    ).toBeTruthy();
    expect(screen.queryByText("share.portal.settled")).toBeNull();
  });

  it("shows what to pay and what to receive when the net is zero", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;

    renderFinance({
      simplified: [
        { ...owed, net_amount: 100_000 },
        { ...receivable, net_amount: 100_000 },
      ],
      transfers: [],
    });

    await waitFor(() => {
      expect(screen.getByText("share.portal.home.toPay")).toBeTruthy();
    });
    expect(screen.getByText(/share\.portal\.home\.toReceive/)).toBeTruthy();
    expect(screen.queryByText("share.portal.settled")).toBeNull();
  });

  it("keeps the net pay QR available when transfer details fail", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;

    renderFinance({
      simplified: [owed],
      transfers: [],
      transfersReady: false,
    });

    await waitFor(() => {
      expect(
        screen.getAllByText("share.portal.finance.detailsUnavailable").length,
      ).toBeGreaterThan(0);
    });
    expect(screen.getByText("share.portal.finance.pay")).toBeTruthy();
    expect(screen.queryByText("share.portal.settled")).toBeNull();
  });

  it("confirms the amount the receiver entered, not the whole batch", async () => {
    settlementApi.list = mock(() =>
      Promise.resolve([batch(100_000)]),
    ) as unknown as typeof settlementApi.list;
    settlementApi.confirm = mock(() => Promise.resolve()) as unknown as typeof settlementApi.confirm;

    renderFinance({
      simplified: [receivable],
      transfers: [
        transfer({ id: "pending-1", amount: 70_000, remaining_amount: 70_000, status: "pending" }),
        transfer({ id: "reported-1", amount: 30_000, remaining_amount: 30_000 }),
      ],
    });

    await waitFor(() => {
      expect(
        screen.getByText("share.portal.finance.batchIncoming"),
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByTestId("confirm-open-member-them"));
    const dialog = screen.getByTestId("receipt-dialog");

    expect(
      within(dialog).getByTestId("receipt-requested").getAttribute("data-amount"),
    ).toBe("100000");
    expect(
      within(dialog).getByTestId("receipt-claimed").getAttribute("data-amount"),
    ).toBe("30000");

    const input = within(dialog).getByLabelText(
      "share.portal.finance.amountReceived",
    ) as HTMLInputElement;
    expect(input.value).toBe("");

    fireEvent.change(input, { target: { value: "40000" } });
    fireEvent.click(within(dialog).getByText("share.portal.confirmReceived"));

    await waitFor(() => {
      expect(settlementApi.confirm).toHaveBeenCalledWith(
        "tenant-1",
        "batch-1",
        40_000,
        undefined,
        expect.any(String),
      );
    });
  });

  it("confirms a reported transfer for its own amount", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;
    paymentApi.approvePayment = mock(() => Promise.resolve()) as unknown as typeof paymentApi.approvePayment;

    renderFinance({
      simplified: [receivable],
      transfers: [transfer({ id: "reported-1", amount: 30_000, remaining_amount: 30_000 })],
    });

    await waitFor(() => {
      expect(
        screen.getByText("share.portal.finance.claimedBy"),
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByTestId("confirm-open-member-them"));
    const dialog = screen.getByTestId("receipt-dialog");
    expect(
      within(dialog).getByTestId("receipt-claimed").getAttribute("data-amount"),
    ).toBe("30000");

    fireEvent.click(within(dialog).getByText("share.portal.finance.useFull"));
    fireEvent.click(within(dialog).getByText("share.portal.confirmReceived"));

    await waitFor(() => {
      expect(paymentApi.approvePayment).toHaveBeenCalledWith(
        "tenant-1",
        "reported-1",
      );
    });
  });

  it("rejects a reported transfer without entering an amount", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;
    paymentApi.rejectPayment = mock(() => Promise.resolve()) as unknown as typeof paymentApi.rejectPayment;

    renderFinance({
      simplified: [receivable],
      transfers: [transfer({ id: "reported-1" })],
    });

    await waitFor(() => {
      expect(screen.getByText("share.portal.finance.claimedBy")).toBeTruthy();
    });
    fireEvent.click(screen.getByTestId("confirm-open-member-them"));
    const dialog = screen.getByTestId("receipt-dialog");
    fireEvent.click(within(dialog).getByText("share.portal.reject"));

    await waitFor(() => {
      expect(paymentApi.rejectPayment).toHaveBeenCalledWith(
        "tenant-1",
        "reported-1",
      );
    });
  });

  it("records a partial receipt through a net batch", async () => {
    settlementApi.list = mock(() => Promise.resolve([])) as unknown as typeof settlementApi.list;
    paymentApi.approvePayment = mock(() => Promise.resolve()) as unknown as typeof paymentApi.approvePayment;
    settlementApi.createNet = mock(() =>
      Promise.resolve({ batch: batch(30_000), qr_payload: null, bank_details: null }),
    ) as unknown as typeof settlementApi.createNet;
    settlementApi.confirm = mock(() => Promise.resolve()) as unknown as typeof settlementApi.confirm;

    renderFinance({
      simplified: [receivable],
      transfers: [transfer({ id: "reported-1", amount: 30_000, remaining_amount: 30_000 })],
    });

    await waitFor(() => {
      expect(
        screen.getByText("share.portal.finance.claimedBy"),
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByTestId("confirm-open-member-them"));
    const dialog = screen.getByTestId("receipt-dialog");
    const input = within(dialog).getByLabelText(
      "share.portal.finance.amountReceived",
    ) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "20000" } });
    fireEvent.click(within(dialog).getByText("share.portal.confirmReceived"));

    await waitFor(() => {
      expect(settlementApi.createNet).toHaveBeenCalledWith("tenant-1", {
        from_member_id: "member-them",
        to_member_id: "member-me",
      });
      expect(settlementApi.confirm).toHaveBeenCalledWith(
        "tenant-1",
        "batch-1",
        20_000,
        undefined,
        expect.any(String),
      );
    });
    expect(paymentApi.approvePayment).not.toHaveBeenCalled();
  });
});
