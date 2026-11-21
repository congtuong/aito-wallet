import { describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen } from "@testing-library/react";

import { CashOutTransferQrDialog } from "../CashOutTransferQrDialog";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

const t = (key: string) => key;

const transfer = {
  id: "transfer-1",
  remaining_amount: 240_000,
  to_member_id: "member-1",
} as unknown as TransferResponse;

const member = {
  id: "member-1",
  name: "Lan",
} as unknown as MemberResponse;

describe("CashOutTransferQrDialog", () => {
  it("has exactly one close control and it dismisses the host dialog", async () => {
    const onOpenChange = jest.fn();

    render(
      <CashOutTransferQrDialog
        open
        tenantId="tenant-1"
        selectedTransferId="transfer-1"
        transfers={[transfer]}
        members={[member]}
        onOpenChange={onOpenChange}
        onSuccess={() => {}}
        t={t}
      />,
    );

    // The QR body only renders once the transfer QR request resolves.
    await screen.findByText("transfer.qr.scanToPay");

    const closeButtons = screen.getAllByRole("button", { name: "Close" });
    expect(closeButtons).toHaveLength(1);

    fireEvent.click(closeButtons[0]);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});
