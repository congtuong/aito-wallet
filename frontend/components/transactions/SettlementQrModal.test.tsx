import { render, screen, waitFor, fireEvent } from "@testing-library/react";

const mockSettlementApi = {
  get: jest.fn(),
  create: jest.fn(),
  createNet: jest.fn(),
  confirm: jest.fn(),
};

jest.mock("@/lib/api", () => ({
  settlementApi: mockSettlementApi,
  formatVnd: (value: number) => `${value} VND`,
}));

jest.mock("qrcode", () => ({
  toDataURL: jest.fn().mockResolvedValue("data:image/png;base64,AAA"),
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "settlement.qr.title": "Settle All",
        "settlement.qr.creating": "Creating...",
        "settlement.qr.summary": "{{count}} debts to {{name}}",
        "settlement.qr.paid": "Payment Completed",
        "settlement.qr.bankNotConfigured": "Bank not configured",
        "settlement.qr.bankNotConfiguredHelp": "Help",
        "settlement.qr.missingQr": "Missing QR",
        "settlement.qr.bankInfo": "Bank Details",
        "settlement.qr.confirmFull": "Confirm Full Payment",
        "settlement.qr.partialPayment": "Record Partial Payment",
        "settlement.qr.markFullPaid": "Mark Fully Paid",
        "settlement.qr.markPartialPaid": "Mark Partially Paid",
        "settlement.qr.enterAmount": "Enter amount",
        "settlement.qr.apply": "Apply",
        "settlement.qr.alreadyPaid": "Already paid",
        "settlement.qr.overpaymentWarning": "Overpayment",
        "settlement.qr.creditCreated": "Credit created",
        "settlement.qr.footer": "Footer",
        "settlement.qr.toast.createFailed": "Create failed",
        "settlement.qr.toast.confirmed": "Confirmed",
        "settlement.qr.toast.confirmFailed": "Confirm failed",
      };
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("next/image", () => ({
  __esModule: true,
  default: ({ src, alt }: { src: string; alt: string }) => (
    <img src={src} alt={alt} />
  ),
}));

import { SettlementQrModal } from "./SettlementQrModal";

const baseBatch = {
  id: "batch-1",
  tenant_id: "tenant-1",
  from_member_id: "member-debtor",
  to_member_id: "member-creditor",
  total_amount: 100000,
  paid_amount: 0,
  remaining_amount: 100000,
  transfer_count: 2,
  status: "pending",
  bank_config_id: null,
  paid_at: null,
  created_by: "member-debtor",
  transfer_ids: [],
  from_member_name: "Debtor",
  to_member_name: "Creditor",
};

describe("SettlementQrModal", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    const response = {
      batch: baseBatch,
      qr_payload: "000201010212",
      bank_details: {
        bank_bin: "970436",
        bank_account_number: "1234",
        bank_account_name: "Creditor",
      },
    };
    mockSettlementApi.create.mockResolvedValue(response);
    mockSettlementApi.createNet.mockResolvedValue(response);
  });

  it("requests a netted batch when the target is a net pair", async () => {
    render(
      <SettlementQrModal
        tenantId="tenant-1"
        toMemberId="member-creditor"
        toMemberName="Creditor"
        totalAmount={40000}
        transferCount={1}
        isCreditor
        fromMemberId="member-debtor"
        netPair
        onClose={jest.fn()}
        onSuccess={jest.fn()}
      />,
    );

    await waitFor(() => {
      expect(mockSettlementApi.createNet).toHaveBeenCalledWith("tenant-1", {
        to_member_id: "member-creditor",
        from_member_id: "member-debtor",
      });
    });
    expect(mockSettlementApi.create).not.toHaveBeenCalled();
  });

  it("shows creditor copy when isCreditor=true", async () => {
    render(
      <SettlementQrModal
        tenantId="tenant-1"
        toMemberId="member-creditor"
        toMemberName="Creditor"
        totalAmount={100000}
        transferCount={2}
        isCreditor
        onClose={jest.fn()}
        onSuccess={jest.fn()}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Confirm Full Payment")).toBeInTheDocument();
      expect(screen.getByText("Record Partial Payment")).toBeInTheDocument();
    });
  });

  it("shows debtor copy when isDebtor=true", async () => {
    render(
      <SettlementQrModal
        tenantId="tenant-1"
        toMemberId="member-creditor"
        toMemberName="Creditor"
        totalAmount={100000}
        transferCount={2}
        isCreditor={false}
        isDebtor
        onClose={jest.fn()}
        onSuccess={jest.fn()}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Mark Fully Paid")).toBeInTheDocument();
      expect(screen.getByText("Mark Partially Paid")).toBeInTheDocument();
    });
  });

  it("hides action buttons when user is neither creditor nor debtor", async () => {
    render(
      <SettlementQrModal
        tenantId="tenant-1"
        toMemberId="member-creditor"
        toMemberName="Creditor"
        totalAmount={100000}
        transferCount={2}
        isCreditor={false}
        isDebtor={false}
        onClose={jest.fn()}
        onSuccess={jest.fn()}
      />,
    );

    await waitFor(() => {
      expect(mockSettlementApi.create).toHaveBeenCalled();
    });

    expect(screen.queryByText("Confirm Full Payment")).not.toBeInTheDocument();
    expect(screen.queryByText("Mark Fully Paid")).not.toBeInTheDocument();
    expect(
      screen.queryByText("Record Partial Payment"),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText("Mark Partially Paid"),
    ).not.toBeInTheDocument();
  });

  it("calls settlementApi.confirm with full remaining when debtor clicks Mark Fully Paid", async () => {
    mockSettlementApi.confirm.mockResolvedValue({
      ...baseBatch,
      status: "paid",
      paid_amount: 100000,
      remaining_amount: 0,
    });
    const onSuccess = jest.fn();
    const onClose = jest.fn();

    render(
      <SettlementQrModal
        tenantId="tenant-1"
        toMemberId="member-creditor"
        toMemberName="Creditor"
        totalAmount={100000}
        transferCount={2}
        isCreditor={false}
        isDebtor
        onClose={onClose}
        onSuccess={onSuccess}
      />,
    );

    const fullBtn = await screen.findByText("Mark Fully Paid");
    fireEvent.click(fullBtn);

    await waitFor(() => {
      expect(mockSettlementApi.confirm).toHaveBeenCalledWith(
        "tenant-1",
        "batch-1",
        100000,
      );
    });
    expect(onSuccess).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });
});
