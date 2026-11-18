import { beforeEach, describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockGet = jest.fn();
const mockUpdate = jest.fn();
const mockSyncPreferred = jest.fn();
const toastSuccess = jest.fn();

jest.mock("@/components/settings/api/user-bank-account", () => ({
  userBankAccountApi: {
    get: (...args: unknown[]) => mockGet(...args),
    update: (...args: unknown[]) => mockUpdate(...args),
  },
}));

jest.mock("@/components/settings/api/bank-list", () => ({
  bankListApi: { list: jest.fn().mockResolvedValue([]) },
}));

jest.mock("@/components/bank-configs/BankSelector", () => ({
  BankSelector: ({ label }: { label: string }) => (
    <div data-testid="bank-selector">{label}</div>
  ),
}));

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ setPreferredBankApp: mockSyncPreferred }),
}));

jest.mock("sonner", () => ({
  toast: {
    success: (...args: unknown[]) => toastSuccess(...args),
    error: jest.fn(),
  },
}));

import { BankConfigForm } from "../BankConfigForm";

const emptyAccount = {
  bank_bin: null,
  bank_account_number: null,
  bank_account_name: null,
  momo_link: null,
  preferred_bank_app: null,
  is_configured: false,
};

function renderForm() {
  return render(<BankConfigForm t={(key) => key} onConfigChange={jest.fn()} />);
}

describe("BankConfigForm payment preference", () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockUpdate.mockReset();
    mockSyncPreferred.mockReset();
    toastSuccess.mockClear();
    mockGet.mockResolvedValue(emptyAccount);
  });

  it("syncs the saved app into the session so the dialog needs no reload", async () => {
    mockUpdate.mockResolvedValue({
      ...emptyAccount,
      preferred_bank_app: "mb",
    });

    renderForm();
    const select = await screen.findByLabelText("profile.bank.preferredApp");
    fireEvent.change(select, { target: { value: "mb" } });
    fireEvent.click(screen.getByText("profile.bank.save"));

    await waitFor(() =>
      expect(mockUpdate).toHaveBeenCalledWith(
        expect.objectContaining({ preferred_bank_app: "mb" }),
      ),
    );
    expect(mockSyncPreferred).toHaveBeenCalledWith("mb");
  });

  it("says saved, not cleared, when only the app is set", async () => {
    mockUpdate.mockResolvedValue({
      ...emptyAccount,
      preferred_bank_app: "mb",
    });

    renderForm();
    const select = await screen.findByLabelText("profile.bank.preferredApp");
    fireEvent.change(select, { target: { value: "mb" } });
    fireEvent.click(screen.getByText("profile.bank.save"));

    await waitFor(() =>
      expect(toastSuccess).toHaveBeenCalledWith("profile.bank.toast.saved"),
    );
  });

  it("says cleared only when every setting is gone", async () => {
    mockUpdate.mockResolvedValue(emptyAccount);

    renderForm();
    await screen.findByLabelText("profile.bank.preferredApp");
    fireEvent.click(screen.getByText("profile.bank.save"));

    await waitFor(() =>
      expect(toastSuccess).toHaveBeenCalledWith("profile.bank.toast.cleared"),
    );
    expect(mockSyncPreferred).toHaveBeenCalledWith(null);
  });
});
