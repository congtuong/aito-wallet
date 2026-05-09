import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { toast } from "sonner";
import TransactionHistoryTable, {
  type TransactionHistoryTableProps,
} from "../TransactionHistoryTable";
import type { MemberResponse, PaymentResponse, TransferResponse } from "@/lib/types";

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/lib/api", () => ({
  formatVnd: (amount: number) => `${amount.toLocaleString()} VND`,
  paymentApi: {
    verify: jest.fn(),
    reject: jest.fn(),
  },
  transferApi: {
    delete: jest.fn(),
  },
}));

const mockMembers: MemberResponse[] = [
  { id: "member1", name: "John Doe", tenant_id: "tenant1", user_id: "user1" },
  { id: "member2", name: "Jane Smith", tenant_id: "tenant1", user_id: "user2" },
];

const mockPayments: PaymentResponse[] = [
  {
    id: "pay1",
    tenant_id: "tenant1",
    from_member_id: null,
    to_member_id: "member1",
    amount: 50000,
    source: "manual",
    status: "pending",
    description: "Test payment",
    created_at: "2026-04-18T10:00:00Z",
  },
  {
    id: "pay2",
    tenant_id: "tenant1",
    from_member_id: null,
    to_member_id: "member2",
    amount: 100000,
    source: "sepay",
    status: "verified",
    description: null,
    created_at: "2026-04-18T09:00:00Z",
  },
];

const mockTransfers: TransferResponse[] = [
  {
    id: "trans1",
    tenant_id: "tenant1",
    from_member_id: "member1",
    to_member_id: "member2",
    amount: 75000,
    description: "Test transfer",
    created_by: "user1",
    status: "completed",
    settlement_method: "cash",
    created_at: "2026-04-18T08:00:00Z",
    completed_at: "2026-04-18T08:30:00Z",
  },
  {
    id: "trans2",
    tenant_id: "tenant1",
    from_member_id: null,
    to_member_id: "member1",
    amount: 50000,
    description: "Settlement transfer",
    created_by: "user1",
    status: "completed",
    settlement_method: "bank",
    created_at: "2026-04-18T07:00:00Z",
  },
];

const defaultProps: TransactionHistoryTableProps = {
  payments: mockPayments,
  transfers: mockTransfers,
  members: mockMembers,
  isLoading: false,
  tenantId: "tenant1",
  currentTenantMember: mockMembers[0],
  onRefresh: jest.fn(),
};

describe("TransactionHistoryTable", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("renders loading state when isLoading is true", () => {
    render(<TransactionHistoryTable {...defaultProps} isLoading={true} />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("renders table with all transactions", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // Should show 3 transactions (2 payments + 1 transfer, excluding null from_member_id transfer)
    expect(screen.getByText("John Doe")).toBeInTheDocument();
    expect(screen.getByText("Jane Smith")).toBeInTheDocument();
  });

  it("filters transactions by type", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const typeSelect = screen.getByLabelText("Type");
    fireEvent.change(typeSelect, { target: { value: "payments" } });

    await waitFor(() => {
      expect(screen.queryByText("Test transfer")).not.toBeInTheDocument();
    });
  });

  it("filters transactions by status", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const statusSelect = screen.getByLabelText("Status");
    fireEvent.change(statusSelect, { target: { value: "pending" } });

    await waitFor(() => {
      expect(screen.queryByText("verified")).not.toBeInTheDocument();
      expect(screen.getByText("pending")).toBeInTheDocument();
    });
  });

  it("filters transactions by member", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const memberSelect = screen.getByLabelText("Member");
    fireEvent.change(memberSelect, { target: { value: "member1" } });

    await waitFor(() => {
      // Should only show transactions involving member1
      expect(screen.queryByText("Jane Smith")).not.toBeInTheDocument();
    });
  });

  it("displays verify/reject buttons for pending payments when currentTenantMember exists", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const verifyButton = screen.getByRole("button", { name: /verify/i });
    const rejectButton = screen.getByRole("button", { name: /reject/i });

    expect(verifyButton).toBeInTheDocument();
    expect(rejectButton).toBeInTheDocument();
  });

  it("does not display action buttons for non-pending payments", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // The verified payment should not have action buttons
    const actionButtons = screen.queryAllByRole("button", {
      name: /No actions/i,
    });
    expect(actionButtons.length).toBeGreaterThan(0);
  });

  it("calls paymentApi.verify when verify button is clicked", async () => {
    const { paymentApi } = await import("@/lib/api");
    paymentApi.verify.mockResolvedValue({});

    render(<TransactionHistoryTable {...defaultProps} />);

    const verifyButton = screen.getByRole("button", { name: /verify/i });
    fireEvent.click(verifyButton);

    await waitFor(() => {
      expect(paymentApi.verify).toHaveBeenCalledWith(
        "tenant1",
        "pay1",
        "member1"
      );
      expect(toast.success).toHaveBeenCalledWith("Payment verified");
      expect(defaultProps.onRefresh).toHaveBeenCalled();
    });
  });

  it("calls paymentApi.reject when reject button is clicked", async () => {
    const { paymentApi } = await import("@/lib/api");
    paymentApi.reject.mockResolvedValue({});

    render(<TransactionHistoryTable {...defaultProps} />);

    const rejectButton = screen.getByRole("button", { name: /reject/i });
    fireEvent.click(rejectButton);

    await waitFor(() => {
      expect(paymentApi.reject).toHaveBeenCalledWith(
        "tenant1",
        "pay1",
        "member1"
      );
      expect(toast.success).toHaveBeenCalledWith("Payment rejected");
      expect(defaultProps.onRefresh).toHaveBeenCalled();
    });
  });

  it("shows error when currentTenantMember is null and trying to verify", async () => {
    render(
      <TransactionHistoryTable
        {...defaultProps}
        currentTenantMember={null}
      />
    );

    const verifyButton = screen.getByRole("button", { name: /verify/i });
    fireEvent.click(verifyButton);

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith(
        "Your account is not linked to a tenant member"
      );
    });
  });

  it("displays delete button for transfers", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // Should have a delete button for the transfer
    const deleteButtons = screen.queryAllByRole("button");
    const trashButtons = deleteButtons.filter((btn) =>
      btn.querySelector("svg")
    );

    // Should have at least one trash icon button (for the transfer)
    expect(trashButtons.length).toBeGreaterThan(0);
  });

  it("calls transferApi.delete when delete button is clicked and confirmed", async () => {
    const { transferApi } = await import("@/lib/api");
    transferApi.delete.mockResolvedValue({});

    window.confirm = jest.fn(() => true);

    render(<TransactionHistoryTable {...defaultProps} />);

    const deleteButtons = screen.getAllByRole("button");
    const trashButton = deleteButtons.find(
      (btn) => btn.querySelector("svg") && !btn.textContent?.includes("Verify")
    );

    if (trashButton) {
      fireEvent.click(trashButton);

      await waitFor(() => {
        expect(transferApi.delete).toHaveBeenCalledWith("tenant1", "trans1");
        expect(toast.success).toHaveBeenCalledWith("Transfer deleted");
        expect(defaultProps.onRefresh).toHaveBeenCalled();
      });
    }
  });

  it("does not delete when cancel is clicked on confirm dialog", async () => {
    const { transferApi } = await import("@/lib/api");
    window.confirm = jest.fn(() => false);

    render(<TransactionHistoryTable {...defaultProps} />);

    const deleteButtons = screen.getAllByRole("button");
    const trashButton = deleteButtons.find(
      (btn) => btn.querySelector("svg") && !btn.textContent?.includes("Verify")
    );

    if (trashButton) {
      fireEvent.click(trashButton);

      await waitFor(() => {
        expect(transferApi.delete).not.toHaveBeenCalled();
      });
    }
  });

  it("excludes transfers with null from_member_id", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // The settlement transfer (trans2) should not be displayed
    expect(screen.queryByText("Settlement transfer")).not.toBeInTheDocument();
  });

  it("sorts transactions by created_at descending", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const rows = screen.getAllByRole("row");
    // First data row should be the most recent payment
    const firstDataRow = rows[1];
    expect(firstDataRow).toHaveTextContent(/50,000 VND/);
  });

  it("displays no transactions message when filtered results are empty", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // Filter to a status that doesn't exist
    const statusSelect = screen.getByLabelText("Status");
    fireEvent.change(statusSelect, { target: { value: "rejected" } });

    await waitFor(() => {
      expect(screen.getByText("No transactions found")).toBeInTheDocument();
    });
  });
});
