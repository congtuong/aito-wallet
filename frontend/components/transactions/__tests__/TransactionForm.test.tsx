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
  })

  describe("Topup mode", () => {
    it("renders correctly with topup mode", () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="topup"
          onSuccess={mockOnSuccess}
        />,
      )

      expect(screen.getByText("Record Manual Payment")).toBeInTheDocument()
      expect(screen.getByLabelText(/member \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/amount \(vnd\) \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/description/i)).toBeInTheDocument()
      expect(screen.getByRole("button", { name: "Record Payment" })).toBeInTheDocument()
    })

    it("shows error when member not selected", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="topup"
          onSuccess={mockOnSuccess}
        />,
      )

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Payment" })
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
          mode="topup"
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      // Open select and choose first member
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "-100" } })

      const submitButton = screen.getByRole("button", { name: "Record Payment" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Please enter a valid amount")
      })
      expect(paymentApi.create).not.toHaveBeenCalled()
    })

    it("submits successfully with valid data", async () => {
      ;(paymentApi.create as jest.Mock).mockResolvedValue({ id: "payment-1" })

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="topup"
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Payment" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(paymentApi.create).toHaveBeenCalledWith("tenant-1", {
          member_id: "1",
          amount: 1000,
          description: undefined,
        })
        expect(toast.success).toHaveBeenCalledWith("Payment recorded successfully")
        expect(mockOnSuccess).toHaveBeenCalled()
      })
    })

    it("handles API error gracefully", async () => {
      ;(paymentApi.create as jest.Mock).mockRejectedValue(new Error("API Error"))

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="topup"
          onSuccess={mockOnSuccess}
        />,
      )

      const memberSelect = screen.getByLabelText(/member \*/i)
      fireEvent.click(memberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Record Payment" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Failed to record payment")
        expect(mockOnSuccess).not.toHaveBeenCalled()
      })
    })
  })

  describe("Transfer mode", () => {
    it("renders correctly with transfer mode", () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      expect(screen.getByText("Create Transfer")).toBeInTheDocument()
      expect(screen.getByLabelText(/from member \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/to member \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/amount \(vnd\) \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/description/i)).toBeInTheDocument()
      expect(screen.getByRole("button", { name: "Create Transfer" })).toBeInTheDocument()
    })

    it("shows error when from member not selected", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Create Transfer" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Please select both members")
      })
      expect(transferApi.create).not.toHaveBeenCalled()
    })

    it("shows error when to member not selected", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      const fromMemberSelect = screen.getByLabelText(/from member \*/i)
      fireEvent.click(fromMemberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Create Transfer" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Please select both members")
      })
      expect(transferApi.create).not.toHaveBeenCalled()
    })

    it("shows error when from and to members are the same", async () => {
      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      const fromMemberSelect = screen.getByLabelText(/from member \*/i)
      fireEvent.click(fromMemberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const toMemberSelect = screen.getByLabelText(/to member \*/i)
      fireEvent.click(toMemberSelect)
      const sameMemberOption = screen.getByText("Alice")
      fireEvent.click(sameMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Create Transfer" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("From and To members cannot be the same")
      })
      expect(transferApi.create).not.toHaveBeenCalled()
    })

    it("submits successfully with valid data", async () => {
      ;(transferApi.create as jest.Mock).mockResolvedValue({ id: "transfer-1" })

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      const fromMemberSelect = screen.getByLabelText(/from member \*/i)
      fireEvent.click(fromMemberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const toMemberSelect = screen.getByLabelText(/to member \*/i)
      fireEvent.click(toMemberSelect)
      const secondMemberOption = screen.getByText("Bob")
      fireEvent.click(secondMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const submitButton = screen.getByRole("button", { name: "Create Transfer" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(transferApi.create).toHaveBeenCalledWith("tenant-1", {
          from_member_id: "1",
          to_member_id: "2",
          amount: 1000,
          description: null,
        })
        expect(toast.success).toHaveBeenCalledWith("Transfer created successfully")
        expect(mockOnSuccess).toHaveBeenCalled()
      })
    })

    it("resets form after successful submission", async () => {
      ;(transferApi.create as jest.Mock).mockResolvedValue({ id: "transfer-1" })

      render(
        <TransactionForm
          tenantId="tenant-1"
          members={mockMembers}
          mode="transfer"
          onSuccess={mockOnSuccess}
        />,
      )

      const fromMemberSelect = screen.getByLabelText(/from member \*/i)
      fireEvent.click(fromMemberSelect)
      const firstMemberOption = screen.getByText("Alice")
      fireEvent.click(firstMemberOption)

      const toMemberSelect = screen.getByLabelText(/to member \*/i)
      fireEvent.click(toMemberSelect)
      const secondMemberOption = screen.getByText("Bob")
      fireEvent.click(secondMemberOption)

      const amountInput = screen.getByLabelText(/amount \(vnd\) \*/i)
      fireEvent.change(amountInput, { target: { value: "1000" } })

      const descriptionInput = screen.getByLabelText(/description/i)
      fireEvent.change(descriptionInput, { target: { value: "Test transfer" } })

      const submitButton = screen.getByRole("button", { name: "Create Transfer" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(mockOnSuccess).toHaveBeenCalled()
      })

      // Check that form is reset
      expect(amountInput).toHaveValue("")
      expect(descriptionInput).toHaveValue("")
    })
  })
})
