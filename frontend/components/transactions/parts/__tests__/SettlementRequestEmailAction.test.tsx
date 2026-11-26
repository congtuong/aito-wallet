import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockRequestPayment = jest.fn();

jest.mock("@/lib/api", () => ({
  settlementApi: {
    requestPayment: (...args: unknown[]) => mockRequestPayment(...args),
  },
}));

import { SettlementRequestEmailAction } from "../SettlementRequestEmailAction";

function makeT() {
  const dict: Record<string, string> = {
    "settlement.request.action": "Email the payment QR",
    "settlement.request.sent": "Queued the QR email to {{email}}",
    "settlement.request.failed": "Could not send the payment request",
    "settlement.request.rateLimited": "Sent recently",
    "settlement.request.noBank": "No bank details",
    "settlement.request.emailDisabled": "Email disabled",
    "settlement.request.notDeliverable": "Not deliverable",
    "settlement.request.reason.noAccount": "No account",
    "settlement.request.reason.noEmail": "No email",
    "settlement.request.reason.optedOut": "Opted out",
    "settlement.request.reason.emailDisabled": "Email disabled",
  };
  return (key: string, vars?: Record<string, string | number>) =>
    (dict[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, name) =>
      String(vars?.[name] ?? ""),
    );
}

describe("SettlementRequestEmailAction", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockRequestPayment.mockResolvedValue({
      queued: true,
      email: "debtor@example.com",
      remaining_amount: 120000,
      transfer_count: 1,
    });
  });

  it("queues the email and reports the address", async () => {
    const onSent = jest.fn();
    render(
      <SettlementRequestEmailAction
        tenantId="tenant-1"
        batchId="batch-1"
        debtorEmail="debtor@example.com"
        t={makeT()}
        onSent={onSent}
      />,
    );

    fireEvent.click(screen.getByText("Email the payment QR"));

    await waitFor(() => {
      expect(mockRequestPayment).toHaveBeenCalledWith("tenant-1", "batch-1");
      expect(onSent).toHaveBeenCalled();
    });

  });

  it("stays disabled and explains a missing account", () => {
    render(
      <SettlementRequestEmailAction
        tenantId="tenant-1"
        batchId="batch-1"
        debtorEmail={null}
        reason="no_account"
        t={makeT()}
      />,
    );

    const button = screen.getByRole("button", {
      name: /Email the payment QR/,
    }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.getByText("No account")).toBeDefined();
    expect(mockRequestPayment).not.toHaveBeenCalled();
  });

  it("distinguishes an opt-out from a missing address", () => {
    render(
      <SettlementRequestEmailAction
        tenantId="tenant-1"
        batchId="batch-1"
        debtorEmail={null}
        reason="opted_out"
        t={makeT()}
      />,
    );

    expect(screen.getByText("Opted out")).toBeDefined();
    expect(screen.queryByText("No email")).toBeNull();
  });

  it("maps the cooldown refusal to its own message", async () => {
    mockRequestPayment.mockRejectedValueOnce(
      { status: 400, message: "too soon", code: "payment_request_too_soon" },
    );
    render(
      <SettlementRequestEmailAction
        tenantId="tenant-1"
        batchId="batch-1"
        debtorEmail="debtor@example.com"
        t={makeT()}
      />,
    );

    fireEvent.click(screen.getByText("Email the payment QR"));

    expect(await screen.findByRole("alert")).toHaveTextContent("Sent recently");
  });

  it("surfaces a missing bank configuration instead of a QR email", async () => {
    mockRequestPayment.mockRejectedValueOnce(
      { status: 400, message: "no bank", code: "no_bank_details" },
    );
    render(
      <SettlementRequestEmailAction
        tenantId="tenant-1"
        batchId="batch-1"
        debtorEmail="debtor@example.com"
        t={makeT()}
      />,
    );

    fireEvent.click(screen.getByText("Email the payment QR"));

    expect(await screen.findByRole("alert")).toHaveTextContent("No bank details");
  });
});
