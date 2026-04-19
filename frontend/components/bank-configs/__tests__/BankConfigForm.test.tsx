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

      expect(screen.getByText("Thêm tài khoản ngân hàng")).toBeInTheDocument()
      expect(screen.getByLabelText(/ngân hàng \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/số tài khoản \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/tên chủ tài khoản \*/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/nhãn/i)).toBeInTheDocument()
      expect(screen.getByRole("button", { name: "Thêm tài khoản" })).toBeInTheDocument()
    })

    it("shows bank dropdown when focusing on bank input", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Tìm ngân hàng...")
      fireEvent.focus(bankInput)

      expect(screen.getByText("Agribank - Ngan Hang Nong Nong Viet Nam")).toBeInTheDocument()
      expect(screen.getByText("TPBank - Tien Phong Commercial Joint Stock Bank")).toBeInTheDocument()
    })

    it("filters banks by search term", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Tìm ngân hàng...")
      fireEvent.focus(bankInput)
      fireEvent.change(bankInput, { target: { value: "TP" } })

      expect(screen.getByText("TPBank - Tien Phong Commercial Joint Stock Bank")).toBeInTheDocument()
      expect(screen.queryByText("Agribank - Ngan Hang Nong Nong Viet Nam")).not.toBeInTheDocument()
    })

    it("selects a bank and fills bank_bin", () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const bankInput = screen.getByPlaceholderText("Tìm ngân hàng...")
      fireEvent.focus(bankInput)
      fireEvent.change(bankInput, { target: { value: "Techcom" } })

      const techcombankOption = screen.getByText("Techcombank - Vietnam Technological and Commercial Joint Stock Bank")
      fireEvent.click(techcombankOption)

      expect(bankInput).toHaveValue("Techcombank")
    })

    it("shows error when required fields are missing", async () => {
      render(
        <BankConfigForm
          onSubmit={mockOnSubmit}
          bankList={mockBankList}
        />,
      )

      const submitButton = screen.getByRole("button", { name: "Thêm tài khoản" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Vui lòng điền đầy đủ thông tin bắt buộc")
      })
      expect(mockOnSubmit).not.toHaveBeenCalled()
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
      const bankInput = screen.getByPlaceholderText("Tìm ngân hàng...")
      fireEvent.focus(bankInput)
      const firstBankOption = screen.getByText("Agribank - Ngan Hang Nong Nong Viet Nam")
      fireEvent.click(firstBankOption)

      // Fill account info
      const accountNumberInput = screen.getByLabelText(/số tài khoản \*/i)
      fireEvent.change(accountNumberInput, { target: { value: "1234567890" } })

      const accountNameInput = screen.getByLabelText(/tên chủ tài khoản \*/i)
      fireEvent.change(accountNameInput, { target: { value: "NGUYEN VAN A" } })

      // Submit
      const submitButton = screen.getByRole("button", { name: "Thêm tài khoản" })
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

      const cancelButton = screen.getByRole("button", { name: "Hủy" })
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
      const bankInput = screen.getByPlaceholderText("Tìm ngân hàng...")
      fireEvent.focus(bankInput)
      const firstBankOption = screen.getByText("Agribank - Ngan Hang Nong Nong Viet Nam")
      fireEvent.click(firstBankOption)

      const accountNumberInput = screen.getByLabelText(/số tài khoản \*/i)
      fireEvent.change(accountNumberInput, { target: { value: "1234567890" } })

      const accountNameInput = screen.getByLabelText(/tên chủ tài khoản \*/i)
      fireEvent.change(accountNameInput, { target: { value: "NGUYEN VAN A" } })

      const submitButton = screen.getByRole("button", { name: "Thêm tài khoản" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(toast.error).toHaveBeenCalledWith("Lưu cấu hình thất bại")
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
      label: "Tài khoản chính",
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

      expect(screen.getByText("Cập nhật tài khoản ngân hàng")).toBeInTheDocument()
      expect(screen.getByPlaceholderText("Agribank")).toBeInTheDocument()
      expect(screen.getByDisplayValue("1234567890")).toBeInTheDocument()
      expect(screen.getByDisplayValue("NGUYEN VAN A")).toBeInTheDocument()
      expect(screen.getByDisplayValue("Tài khoản chính")).toBeInTheDocument()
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

      const submitButton = screen.getByRole("button", { name: "Cập nhật" })
      fireEvent.click(submitButton)

      await waitFor(() => {
        expect(mockOnSubmit).toHaveBeenCalledWith({
          bank_bin: "970418",
          bank_account_number: "1234567890",
          bank_account_name: "NGUYEN VAN A",
          label: "Tài khoản chính",
          is_default: true,
        })
      })
    })
  })
})
