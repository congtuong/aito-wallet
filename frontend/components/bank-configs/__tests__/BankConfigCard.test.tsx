jest.mock('@/lib/locale-context', () => ({ useLocale: () => ({ t: (key) => { const dict = { 'finance.title': 'Finance Hub', 'finance.subtitle': 'Manage group expenses', 'finance.newEntry': 'New Entry', 'finance.tabs.expenses': 'Expenses', 'finance.tabs.payments': 'Payments', 'finance.tabs.transfers': 'Transfers', 'finance.tabs.auditLog': 'Audit Log', 'common.dashboard': 'Dashboard', 'common.finance': 'Finance', 'common.community': 'Community', 'common.settings': 'Settings', 'common.edit': 'Edit', 'common.delete': 'Delete', 'settings.bank.default': 'Default', 'settings.bank.accountNumber': 'Account Number', 'settings.bank.accountName': 'Account Name', 'transactions.title': 'Transactions', 'transactions.filter.type': 'Type', 'transactions.filter.status': 'Status', 'transactions.filter.member': 'Member', 'transactions.filter.allTypes': 'All Types', 'transactions.filter.allStatuses': 'All Statuses', 'transactions.filter.allMembers': 'All Members', 'transactions.type.topup': 'Topup', 'transactions.type.transfer': 'Transfer', 'transactions.status.pending': 'Pending', 'transactions.status.completed': 'Completed', 'transactions.status.rejected': 'Rejected', 'transactions.actions.verify': 'Verify', 'transactions.actions.reject': 'Reject', 'transactions.actions.delete': 'Delete' }; return dict[key] || key; }, locale: 'en' }) }));
import { render, screen, fireEvent } from "@testing-library/react"
import { BankConfigCard } from "../BankConfigCard"
import type { BankConfigResponse } from "@/lib/types"

const mockConfig: BankConfigResponse = {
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

const mockOnEdit = jest.fn()
const mockOnDelete = jest.fn()

describe("BankConfigCard", () => {
  beforeEach(() => {
    jest.clearAllMocks()
  })

  it("renders bank information correctly", () => {
    render(
      <BankConfigCard
        config={mockConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    expect(screen.getByText("Agribank")).toBeInTheDocument()
    expect(screen.getByText("Ngan Hang Nong Nong Viet Nam")).toBeInTheDocument()
    expect(screen.getByText("123****7890")).toBeInTheDocument()
    expect(screen.getByText("NGUYEN VAN A")).toBeInTheDocument()
    expect(screen.getByText("Default")).toBeInTheDocument()
    expect(screen.getByText("Primary account")).toBeInTheDocument()
  })

  it("masks account number correctly", () => {
    const shortAccountConfig = {
      ...mockConfig,
      bank_account_number: "123",
    }

    render(
      <BankConfigCard
        config={shortAccountConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    expect(screen.getByText("123")).toBeInTheDocument()
  })

  it("shows edit and delete buttons when canEdit is true", () => {
    render(
      <BankConfigCard
        config={mockConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    const editButton = screen.getByTitle("Edit")
    const deleteButton = screen.getByTitle("Delete")

    expect(editButton).toBeInTheDocument()
    expect(deleteButton).toBeInTheDocument()
  })

  it("hides edit and delete buttons when canEdit is false", () => {
    render(
      <BankConfigCard
        config={mockConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={false}
      />,
    )

    const editButton = screen.queryByTitle("Edit")
    const deleteButton = screen.queryByTitle("Delete")

    expect(editButton).not.toBeInTheDocument()
    expect(deleteButton).not.toBeInTheDocument()
  })

  it("calls onEdit when edit button is clicked", () => {
    render(
      <BankConfigCard
        config={mockConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    const editButton = screen.getByTitle("Edit")
    fireEvent.click(editButton)

    expect(mockOnEdit).toHaveBeenCalledTimes(1)
  })

  it("calls onDelete when delete button is clicked", () => {
    render(
      <BankConfigCard
        config={mockConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    const deleteButton = screen.getByTitle("Delete")
    fireEvent.click(deleteButton)

    expect(mockOnDelete).toHaveBeenCalledTimes(1)
  })

  it("does not show default badge when is_default is false", () => {
    const nonDefaultConfig = {
      ...mockConfig,
      is_default: false,
    }

    render(
      <BankConfigCard
        config={nonDefaultConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    expect(screen.queryByText("Default")).not.toBeInTheDocument()
  })

  it("does not show label badge when label is null", () => {
    const noLabelConfig = {
      ...mockConfig,
      label: null,
    }

    render(
      <BankConfigCard
        config={noLabelConfig}
        onEdit={mockOnEdit}
        onDelete={mockOnDelete}
        canEdit={true}
      />,
    )

    expect(screen.queryByText("Primary account")).not.toBeInTheDocument()
  })
})
