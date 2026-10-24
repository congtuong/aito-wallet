jest.mock('@/components/members/context/locale-context', () => ({ useLocale: () => ({ t: (key) => { const dict = { 'finance.title': 'Finance Hub', 'finance.subtitle': 'Manage group expenses', 'finance.newEntry': 'New Entry', 'finance.tabs.expenses': 'Expenses', 'finance.tabs.payments': 'Payments', 'finance.tabs.transfers': 'Transfers', 'finance.tabs.auditLog': 'Audit Log', 'common.dashboard': 'Dashboard', 'common.finance': 'Finance', 'common.community': 'Community', 'common.settings': 'Settings', 'common.edit': 'Edit', 'common.delete': 'Delete', 'common.verify': 'Verify', 'common.reject': 'Reject', 'common.approve': 'Approve', 'settings.bank.default': 'Default', 'settings.bank.accountNumber': 'Account Number', 'settings.bank.accountName': 'Account Name', 'transactions.title': 'Transactions', 'transactions.filter.type': 'Type', 'transactions.filter.status': 'Status', 'transactions.filter.member': 'Member', 'transactions.filter.allTypes': 'All Types', 'transactions.filter.allStatuses': 'All Statuses', 'transactions.filter.allMembers': 'All Members', 'transactions.filter.payments': 'Payments', 'transactions.filter.transfers': 'Transfers', 'transactions.filter.pending': 'Pending', 'transactions.filter.completed': 'Completed', 'transactions.filter.verified': 'Verified', 'transactions.filter.rejected': 'Rejected', 'transactions.type.topup': 'Topup', 'transactions.type.transfer': 'Transfer', 'transactions.status.pending': 'Pending', 'transactions.status.completed': 'Completed', 'transactions.status.rejected': 'Rejected', 'transactions.actions.verify': 'Verify', 'transactions.actions.reject': 'Reject', 'transactions.actions.delete': 'Delete', 'transactions.table.type': 'Type', 'transactions.table.from': 'From', 'transactions.table.to': 'To', 'transactions.table.amount': 'Amount', 'transactions.table.status': 'Status', 'transactions.table.source': 'Source', 'transactions.table.date': 'Date', 'transactions.table.actions': 'Actions', 'transactions.empty': 'No transactions found', 'transactions.unknown': 'Unknown', 'transactions.noActions': 'No actions', 'transactions.toast.unlinked': 'Your account is not linked to a tenant member', 'transactions.toast.paymentVerified': 'Payment verified', 'transactions.toast.paymentRejected': 'Payment rejected', 'transactions.toast.transferDeleted': 'Transfer deleted', 'transactions.confirmDelete': 'Are you sure?' }; return dict[key] || key; }, locale: 'en' }) }));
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

import { paymentApi, transferApi, formatVnd } from "@/lib/api";

jest.mock("@/lib/api", () => ({
  formatVnd: jest.fn((amount: number) => `${amount.toLocaleString()} VND`),
  paymentApi: {
    verify: jest.fn(),
    reject: jest.fn(),
    approvePayment: jest.fn(),
    rejectPayment: jest.fn(),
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
    const mockConfirm = jest.fn(() => true);
    window.confirm = mockConfirm;
    (global as unknown as typeof globalThis).confirm = mockConfirm;
  });

  it("renders loading state when isLoading is true", () => {
    render(<TransactionHistoryTable {...defaultProps} isLoading={true} />);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("renders table with all transactions", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // Should show transactions involving members
    expect(screen.getAllByText("John Doe").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Jane Smith").length).toBeGreaterThan(0);
  });

  it("filters transactions by type", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const typeSelect = screen.getByLabelText("Type");
    fireEvent.click(typeSelect);
    const paymentsOption = screen.getByRole("option", { name: "Payments" });
    fireEvent.click(paymentsOption);

    await waitFor(() => {
      expect(screen.queryByText("Test transfer")).not.toBeInTheDocument();
    });
  });

  it("filters transactions by status", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const statusSelect = screen.getByLabelText("Status");
    fireEvent.click(statusSelect);
    const pendingOption = screen.getByRole("option", { name: "Pending" });
    fireEvent.click(pendingOption);

    await waitFor(() => {
      expect(screen.queryByText("verified")).not.toBeInTheDocument();
      expect(screen.getAllByText("pending")).toHaveLength(1);
    });
  });

  it("filters transactions by member", async () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const memberSelect = screen.getByLabelText("Member");
    fireEvent.click(memberSelect);
    const memberOption = screen.getByRole("option", { name: "John Doe" });
    fireEvent.click(memberOption);

    await waitFor(() => {
      // Should only show transactions involving member1
      // mockPayments[1] involves only member2, so it should be hidden
      // However, mockTransfers[0] involves both member1 and member2, so Jane Smith will still be visible in that row
      // We check for "sepay" which is unique to mockPayments[1]
      expect(screen.queryByText("sepay")).not.toBeInTheDocument();
      expect(screen.getByText("manual")).toBeInTheDocument();
    });
  });

  it("displays verify/reject buttons for pending payments when currentTenantMember exists", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    const verifyButton = screen.getByTitle("Verify");
    const rejectButton = screen.getByTitle("Reject");

    expect(verifyButton).toBeInTheDocument();
    expect(rejectButton).toBeInTheDocument();
  });

  it("does not display action buttons for non-pending payments", () => {
    render(<TransactionHistoryTable {...defaultProps} />);

    // The verified payment should not have action buttons
    const noActionsLabels = screen.queryAllByText("No actions");
    expect(noActionsLabels.length).toBeGreaterThan(0);
  });

  it("calls paymentApi.verify when verify button is clicked", async () => {
    (paymentApi.verify as jest.Mock).mockResolvedValue({});

    render(<TransactionHistoryTable {...defaultProps} />);

    const verifyButton = screen.getByTitle("Verify");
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
    (paymentApi.reject as jest.Mock).mockResolvedValue({});

    render(<TransactionHistoryTable {...defaultProps} />);

    const rejectButton = screen.getByTitle("Reject");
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

  it("hides verify/reject buttons when currentTenantMember is null", () => {
    render(
      <TransactionHistoryTable
        {...defaultProps}
        currentTenantMember={null}
      />
    );

    expect(screen.queryByTitle("Verify")).not.toBeInTheDocument();
    expect(screen.queryByTitle("Reject")).not.toBeInTheDocument();
    expect(screen.getAllByText("No actions").length).toBeGreaterThan(0);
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
    (transferApi.delete as jest.Mock).mockResolvedValue({});
    window.confirm = jest.fn(() => true);

    render(<TransactionHistoryTable {...defaultProps} />);

    const deleteButton = screen.getByTitle("Delete");
    fireEvent.click(deleteButton);

    await waitFor(() => {
      expect(transferApi.delete).toHaveBeenCalledWith("tenant1", "trans1");
      expect(toast.success).toHaveBeenCalledWith("Transfer deleted");
      expect(defaultProps.onRefresh).toHaveBeenCalled();
    });
  });

  it("does not delete when cancel is clicked on confirm dialog", async () => {
    const mockConfirm = jest.fn(() => false);
    window.confirm = mockConfirm;
    (globalThis as unknown as typeof globalThis).confirm = mockConfirm;

    render(<TransactionHistoryTable {...defaultProps} />);

    const deleteButton = screen.getByTitle("Delete");
    fireEvent.click(deleteButton);

    await waitFor(() => {
      expect(mockConfirm).toHaveBeenCalled();
    });
    expect(transferApi.delete).not.toHaveBeenCalled();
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
    fireEvent.click(statusSelect);
    const rejectedOption = screen.getByRole("option", { name: "Rejected" });
    fireEvent.click(rejectedOption);

    await waitFor(() => {
      expect(screen.getByText("No transactions found")).toBeInTheDocument();
    });
  });
});
