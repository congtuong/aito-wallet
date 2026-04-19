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
  label: "Tài khoản chính",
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
    expect(screen.getByText("STK: 123****7890")).toBeInTheDocument()
    expect(screen.getByText("NGUYEN VAN A")).toBeInTheDocument()
    expect(screen.getByText("Mặc định")).toBeInTheDocument()
    expect(screen.getByText("Tài khoản chính")).toBeInTheDocument()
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

    expect(screen.getByText("STK: 123")).toBeInTheDocument()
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

    const editButton = screen.getByRole("button", { name: /edit/i })
    const deleteButton = screen.getByRole("button", { name: /delete/i })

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

    const editButton = screen.queryByRole("button", { name: /edit/i })
    const deleteButton = screen.queryByRole("button", { name: /delete/i })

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

    const editButton = screen.getByRole("button", { name: /edit/i })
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

    const deleteButton = screen.getByRole("button", { name: /delete/i })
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

    expect(screen.queryByText("Mặc định")).not.toBeInTheDocument()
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

    expect(screen.queryByText("Tài khoản chính")).not.toBeInTheDocument()
  })
})
