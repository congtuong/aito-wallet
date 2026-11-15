import { describe, expect, jest, test } from "bun:test";

import { render, screen, waitFor } from "@testing-library/react";

import { NotificationSettlementCard } from "../parts/NotificationSettlementCard";
import type { NotificationResponse } from "@/components/notifications/types/notification";

jest.mock("qrcode", () => ({
  toDataURL: jest.fn().mockResolvedValue("data:image/png;base64,qr"),
}));

jest.mock("@/lib/api", () => ({
  formatVnd: (amount: number) => `${amount.toLocaleString("en-US")} VND`,
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "notifications.settlement.amount": "Amount to pay",
        "notifications.settlement.total": "Bill total",
        "notifications.settlement.payer": "Pay to",
        "notifications.settlement.bank": "Bank account",
        "notifications.settlement.accountNumber": "Account number",
        "notifications.settlement.accountName": "Account name",
        "notifications.settlement.transferContent": "Transfer content",
        "notifications.settlement.payNow": "Open payment page",
        "notifications.settlement.noBank": "No bank account configured",
        "notifications.settlement.qrAlt": "Payment QR code",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

function notification(overrides: Partial<NotificationResponse> = {}): NotificationResponse {
  return {
    id: "notif-1",
    tenant_id: "tenant-1",
    member_id: "member-1",
    type: "cash_out_closed",
    title: "Bill closed",
    message: "Pay 50,000 VND",
    is_read: false,
    created_at: "2026-01-01T00:00:00Z",
    notif_metadata: {
      share_amount: 50000,
      total_amount: 150000,
      payer_name: "Payer",
      transfer_content: "BMABC123",
      qr_payload: "EMV-PAYLOAD",
      bank_details: {
        bank_bin: "970436",
        bank_account_number: "1234567890",
        bank_account_name: "PAYER NAME",
      },
      links: {
        app: "/t/tenant-1/finance?cashOut=cash-1",
        share: "/t/tenant-1/share/settle",
      },
    },
    ...overrides,
  };
}

describe("NotificationSettlementCard", () => {
  test("renders amount, bank details, transfer content, QR and the preferred link", async () => {
    render(<NotificationSettlementCard notification={notification()} preferShareLink />);

    expect(screen.getByText("50,000 VND")).toBeInTheDocument();
    expect(screen.getByText("1234567890")).toBeInTheDocument();
    expect(screen.getByText("PAYER NAME")).toBeInTheDocument();
    expect(screen.getByText("BMABC123")).toBeInTheDocument();

    const link = screen.getByRole("link", { name: "Open payment page" });
    expect(link).toHaveAttribute("href", "/t/tenant-1/share/settle");

    await waitFor(() => {
      const src = screen
        .getByAltText("Payment QR code")
        .getAttribute("src");
      expect(src?.startsWith("data:image/png")).toBe(true);
    });
  });

  test("falls back to a link when no bank source is configured", async () => {
    render(
      <NotificationSettlementCard
        notification={notification({
          notif_metadata: {
            share_amount: 50000,
            links: { app: "/t/tenant-1/finance?cashOut=cash-1" },
          },
        })}
      />,
    );

    expect(screen.getByText("No bank account configured")).toBeInTheDocument();
    expect(screen.queryByAltText("Payment QR code")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open payment page" })).toHaveAttribute(
      "href",
      "/t/tenant-1/finance?cashOut=cash-1",
    );
  });

  test("ignores other notification types", () => {
    const { container } = render(
      <NotificationSettlementCard
        notification={notification({ type: "cash_out_approval" })}
      />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});
