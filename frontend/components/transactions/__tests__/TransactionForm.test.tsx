jest.mock('@/components/members/context/locale-context', () => ({ useLocale: () => ({ t: (key) => { const dict = { 'finance.title': 'Finance Hub', 'finance.subtitle': 'Manage group expenses', 'finance.newEntry': 'New Entry', 'finance.tabs.expenses': 'Expenses', 'finance.tabs.payments': 'Payments', 'finance.tabs.transfers': 'Transfers', 'finance.tabs.auditLog': 'Audit Log', 'common.dashboard': 'Dashboard', 'common.finance': 'Finance', 'common.community': 'Community', 'common.settings': 'Settings', 'common.edit': 'Edit', 'common.delete': 'Delete', 'settings.bank.default': 'Default', 'settings.bank.accountNumber': 'Account Number', 'settings.bank.accountName': 'Account Name', 'transactions.title': 'Transactions', 'transactions.filter.type': 'Type', 'transactions.filter.status': 'Status', 'transactions.filter.member': 'Member', 'transactions.filter.allTypes': 'All Types', 'transactions.filter.allStatuses': 'All Statuses', 'transactions.filter.allMembers': 'All Members', 'transactions.type.topup': 'Topup', 'transactions.type.transfer': 'Transfer', 'transactions.status.pending': 'Pending', 'transactions.status.completed': 'Completed', 'transactions.status.rejected': 'Rejected', 'transactions.actions.verify': 'Verify', 'transactions.actions.reject': 'Reject', 'transactions.actions.delete': 'Delete' }; return dict[key] || key; }, locale: 'en' }) }));
import { render, screen, fireEvent, waitFor } from "@testing-library/react"
import { toast } from "sonner"
import { TransactionForm } from "../TransactionForm"
import { paymentApi, transferApi } from "@/lib/api"
import type { MemberResponse } from "@/lib/types"

// Mock the API and toast
jest.mock("@/lib/api", () => ({
  paymentApi: {
    create: jest.fn(),
  },
  transferApi: {
    create: jest.fn(),
  },
  formatVnd: jest.fn((amount) => `${amount.toLocaleString()} đ`),
}))

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

const mockMembers: MemberResponse[] = [
  { id: "1", tenant_id: "tenant-1", name: "Alice", balance: 1000, role: "member", joined_at: "2024-01-01" },
  { id: "2", tenant_id: "tenant-1", name: "Bob", balance: 2000, role: "member", joined_at: "2024-01-01" },
]

const mockOnSuccess = jest.fn()

describe("TransactionForm", () => {
  beforeEach(() => {
    jest.clearAllMocks()
    jest.spyOn(console, "error").mockImplementation(() => {})
  })

  afterEach(() => {
    ;(console.error as jest.Mock).mockRestore()
  })

  describe("Cash recording", () => {
    it("renders the cash form", () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          onSuccess={mockOnSuccess}
        />,
      )

      expect(screen.getByRole("heading", { name: "Record Cash Payment" })).toBeInTheDocument()
      expect(screen.getByLabelText(/member \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/amount \(vnd\) \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/description/i)).toBeInTheDocument()
      expect(screen.getByRole("button", { name: "Record Cash" })).toBeInTheDocument()
    })

    it("shows error when member not selected", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          onSuccess={mockOnSuccess}
        />,
      )

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Cash" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Please select a member")
      })
      expect(paymentApi.create).not.toHaveBeenCalled()
    })

    it("shows error when amount is invalid", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      // Open select and choose first member
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByRole("option", { name: "Alice" })
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "0" } })

      const submitButton = screen.getByRole("button", { name: "Record Cash" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Please enter a valid amount")
      }, { timeout: 2000 })
      expect(paymentApi.create).not.toHaveBeenCalled()
    })

    it("submits successfully with valid data", async () => {
      ;(paymentApi.create as jest.Mock).mockResolvedValue({ id: "payment-1" })

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByRole("option", { name: "Alice" })
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Cash" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(paymentApi.create).toHaveBeenCalledWith(
          "tenant-1",
          {
            member_id: "1",
            amount: 1000,
            description: undefined,
          },
          expect.any(String),
        )
        expect(toast.success).toHaveBeenCalledWith("Cash applied to the member's invoice debt")
        expect(mockOnSuccess).toHaveBeenCalled()
      })
    })

    it("handles API error gracefully", async () => {
      // The backend's reason must reach the admin (e.g. no invoice debt).
      ;(paymentApi.create as jest.Mock).mockRejectedValue(
        new Error("No outstanding invoice debt to apply this payment to."),
      )

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByRole("option", { name: "Alice" })
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Cash" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith(
          "No outstanding invoice debt to apply this payment to.",
        )
        expect(mockOnSuccess).not.toHaveBeenCalled()
      })
    })
  })
});
