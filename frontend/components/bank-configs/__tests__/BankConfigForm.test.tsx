jest.mock('@/lib/locale-context', () => ({ useLocale: () => ({ t: (key) => { const dict = { 'finance.title': 'Finance Hub', 'finance.subtitle': 'Manage group expenses', 'finance.newEntry': 'New Entry', 'finance.tabs.expenses': 'Expenses', 'finance.tabs.payments': 'Payments', 'finance.tabs.transfers': 'Transfers', 'finance.tabs.auditLog': 'Audit Log', 'common.dashboard': 'Dashboard', 'common.finance': 'Finance', 'common.community': 'Community', 'common.settings': 'Settings', 'common.edit': 'Edit', 'common.delete': 'Delete', 'settings.bank.default': 'Default', 'settings.bank.accountNumber': 'Account Number', 'settings.bank.accountName': 'Account Name', 'transactions.title': 'Transactions', 'transactions.filter.type': 'Type', 'transactions.filter.status': 'Status', 'transactions.filter.member': 'Member', 'transactions.filter.allTypes': 'All Types', 'transactions.filter.allStatuses': 'All Statuses', 'transactions.filter.allMembers': 'All Members', 'transactions.type.topup': 'Topup', 'transactions.type.transfer': 'Transfer', 'transactions.status.pending': 'Pending', 'transactions.status.completed': 'Completed', 'transactions.status.rejected': 'Rejected', 'transactions.actions.verify': 'Verify', 'transactions.actions.reject': 'Reject', 'transactions.actions.delete': 'Delete' }; return dict[key] || key; }, locale: 'en' }) }));
import { render, screen, fireEvent, waitFor } from "@testing-library/react"
import { toast } from "sonner"
import { BankConfigForm } from "../BankConfigForm"
import type { BankOption, BankConfigCreate, BankConfigResponse } from "@/lib/types"

// Mock toast
jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}))

const mockBankList: BankOption[] = [
  { id: 1, name: "Ngan Hang Nong Nong Viet Nam", code: "VB", bin: "970418", shortName: "Agribank" },
  { id: 2, name: "Tien Phong Commercial Joint Stock Bank", code: "TP", bin: "970423", shortName: "TPBank" },
  { id: 3, name: "Vietnam Technological and Commercial Joint Stock Bank", code: "TCB", bin: "970436", shortName: "Techcombank" },
]

const mockOnSubmit = jest.fn()
const mockOnCancel = jest.fn()

describe("BankConfigForm", () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  describe("Create mode (no initialData)", () => {
    it("renders correctly in create mode", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      expect(screen.getByText("Add bank account")).toBeInTheDocument()
      expect(screen.getByLabelText(/bank \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/account number \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/account name \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/label/i)).toBeInTheDocument()
      expect(screen.getByRole("button", { name: "Add account" })).toBeInTheDocument()
    })

    it("shows bank dropdown when focusing on bank input", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Select bank...")
      fireEvent.focus(bankInput)

      expect(screen.getByText("Agribank")).toBeInTheDocument()
      expect(screen.getByText("TPBank")).toBeInTheDocument()
    })

    it("filters banks by search term", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Select bank...")
      fireEvent.focus(bankInput)
      fireEvent.change(bankInput, { target: { value: "TP" } })

      expect(screen.getByText("TPBank")).toBeInTheDocument()
      expect(screen.queryByText("Agribank")).not.toBeInTheDocument()
    })

    it("selects a bank and fills bank_bin", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Select bank...")
      fireEvent.focus(bankInput)
      fireEvent.change(bankInput, { target: { value: "Techcom" } })

      const techcombankOption = screen.getByText("Techcombank")
      fireEvent.click(techcombankOption)

      expect(bankInput).toHaveValue("Techcombank")
    })

    it("shows that submit button is disabled when required fields are missing", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const submitButton = screen.getByRole("button", { name: "Add account" })
      expect(submitButton).toBeDisabled()
    })

    it("submits successfully with valid data", async () => {
      mockOnSubmit.mockResolvedValue(undefined)

      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      // Select bank
      const bankInput = screen.getByPlaceholderText("Select bank...")
      fireEvent.focus(bankInput)
      const firstBankOption = screen.getByText("Agribank")
      fireEvent.click(firstBankOption)

      // Fill account info
      const accountNumberInput = screen.getByLabelText(/account number \*/i)
      fireEvent.change(accountNumberInput, { target: { value: "1234567890" } })

      const accountNameInput = screen.getByLabelText(/account name \*/i)
      fireEvent.change(accountNameInput, { target: { value: "NGUYEN VAN A" } })

      // Submit
      const submitButton = screen.getByRole("button", { name: "Add account" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(mockOnSubmit).toHaveBeenCalledWith({
          bank_bin: "970418",
          bank_account_number: "1234567890",
          bank_account_name: "NGUYEN VAN A",
          label: undefined,
          is_default: false,
        })
      })
    })

    it("calls onCancel when cancel button is clicked", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
          onCancel={mockOnCancel}
        />,
      )

      const cancelButton = screen.getByRole("button", { name: "Cancel" })
      fireEvent.click(cancelButton)

      expect(mockOnCancel).toHaveBeenCalled()
    })

    it("handles submit errors gracefully", async () => {
      mockOnSubmit.mockRejectedValue(new Error("API Error"))

      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      // Fill form
      const bankInput = screen.getByPlaceholderText("Select bank...")
      fireEvent.focus(bankInput)
      const firstBankOption = screen.getByText("Agribank")
      fireEvent.click(firstBankOption)

      const accountNumberInput = screen.getByLabelText(/account number \*/i)
      fireEvent.change(accountNumberInput, { target: { value: "1234567890" } })

      const accountNameInput = screen.getByLabelText(/account name \*/i)
      fireEvent.change(accountNameInput, { target: { value: "NGUYEN VAN A" } })

      const submitButton = screen.getByRole("button", { name: "Add account" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Failed to save configuration")
      })
    })
  })

  describe("Edit mode (with initialData)", () => {
    const mockInitialData: BankConfigResponse = {
      id: "1",
      tenant_id: "tenant-1",
      bank_bin: "970418",
      bank_name: "Ngan Hang Nong Nong Viet Nam",
      bank_short_name: "Agribank",
      bank_account_number: "1234567890",
      bank_account_name: "NGUYEN VAN A",
      label: "Primary account",
      is_default: true,
      created_at: "2024-01-01T00:00:00Z",
    }

    it("renders correctly in edit mode with initial data", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          initialData={mockInitialData}
          bankList={mockBankList}
        />,
      )

      expect(screen.getByText("Update bank account")).toBeInTheDocument()
      expect(screen.getByPlaceholderText("Agribank - Ngan Hang Nong Nong Viet Nam")).toBeInTheDocument()
      expect(screen.getByDisplayValue("1234567890")).toBeInTheDocument()
      expect(screen.getByDisplayValue("NGUYEN VAN A")).toBeInTheDocument()
      expect(screen.getByDisplayValue("Primary account")).toBeInTheDocument()
      expect(screen.getByRole("checkbox")).toBeChecked()
    })

    it("updates with correct button text", async () => {
      mockOnSubmit.mockResolvedValue(undefined)

      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          initialData={mockInitialData}
          bankList={mockBankList}
        />,
      )

      const submitButton = screen.getByRole("button", { name: "Update" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(mockOnSubmit).toHaveBeenCalledWith({
          bank_bin: "970418",
          bank_account_number: "1234567890",
          bank_account_name: "NGUYEN VAN A",
          label: "Primary account",
          is_default: true,
        })
      })
    })
  })
})
