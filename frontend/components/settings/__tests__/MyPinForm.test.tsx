import { describe, it, expect, jest, beforeEach, afterEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockSetMyPin = jest.fn();
const mockSendMyPinCode = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock("sonner", () => ({
  toast: {
    success: mockToastSuccess,
    error: mockToastError,
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "settings.myPin.title": "My PIN",
        "settings.myPin.newLabel": "New 6-digit PIN",
        "settings.myPin.currentLabel": "Current 6-digit PIN",
        "settings.myPin.save": "Save PIN",
        "settings.myPin.saved": "Your PIN has been updated",
        "settings.myPin.saveFailed": "Failed to update your PIN",
        "settings.myPin.invalidFormat": "The PIN must be exactly 6 digits.",
        "settings.myPin.currentRequired": "Enter your current PIN to change it.",
        "settings.myPin.invalidCurrent": "That current PIN is not correct.",
        "settings.myPin.codeLabel": "Confirmation code",
        "settings.myPin.codeHelp":
          "We sent a 6-digit code to the email on your account. Enter it to confirm the change.",
        "settings.myPin.codeRequired": "Enter the code we emailed you.",
        "settings.myPin.codeSent":
          "We sent a 6-digit code to your account email. Enter it below to confirm.",
        "settings.myPin.invalidCode": "That code is not right or has expired.",
        "settings.myPin.codeResend": "Send a new code",
        "settings.myPin.codeSending": "Sending…",
        "settings.myPin.codeSendFailed": "We could not send the code. Try again.",
        "settings.common.saving": "Saving…",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

import { memberApi } from "@/components/members/api/member";
import { MyPinForm } from "../group/MyPinForm";

/** The backend's refusal, as the API client surfaces it: the `detail`
 *  string becomes the error message. */
function apiError(detail: string) {
  return Object.assign(new Error(detail), { status: 403 });
}

describe("MyPinForm", () => {
  const originalSetMyPin = memberApi.setMyPin;
  const originalSendMyPinCode = memberApi.sendMyPinCode;

  beforeEach(() => {
    jest.clearAllMocks();
    mockSetMyPin.mockResolvedValue({ ok: true });
    mockSendMyPinCode.mockResolvedValue({ email_sent: true });
    memberApi.setMyPin = mockSetMyPin as unknown as typeof memberApi.setMyPin;
    memberApi.sendMyPinCode = mockSendMyPinCode as unknown as typeof memberApi.sendMyPinCode;
  });

  afterEach(() => {
    memberApi.setMyPin = originalSetMyPin;
    memberApi.sendMyPinCode = originalSendMyPinCode;
  });

  it("sets a PIN for the first time without asking for the current one", async () => {
    render(<MyPinForm tenantId="t1" hasPin={false} />);

    expect(screen.queryByLabelText("Current 6-digit PIN")).toBeNull();

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "123456" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(mockSetMyPin).toHaveBeenCalledWith(
        "t1",
        "123456",
        undefined,
        undefined,
      );
    });
  });

  it("asks for the current PIN when the member already has one", async () => {
    render(<MyPinForm tenantId="t1" hasPin={true} />);

    const currentPin = screen.getByLabelText("Current 6-digit PIN");
    expect(currentPin).toBeInTheDocument();

    fireEvent.change(currentPin, { target: { value: "111111" } });
    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "222222" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(mockSetMyPin).toHaveBeenCalledWith(
        "t1",
        "222222",
        "111111",
        undefined,
      );
    });
  });

  it("refuses a wrong current PIN with an inline error", async () => {
    mockSetMyPin.mockRejectedValue(apiError("invalid_current_pin"));

    render(<MyPinForm tenantId="t1" hasPin={true} />);

    fireEvent.change(screen.getByLabelText("Current 6-digit PIN"), {
      target: { value: "999999" },
    });
    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "222222" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(screen.getByTestId("my-pin-error")).toHaveTextContent(
        "That current PIN is not correct.",
      );
    });
  });

  it("reveals the current PIN field when the backend says it is required", async () => {
    mockSetMyPin.mockRejectedValue(apiError("current_pin_required"));

    render(<MyPinForm tenantId="t1" hasPin={false} />);

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "222222" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(screen.getByTestId("my-pin-error")).toHaveTextContent(
        "Enter your current PIN to change it.",
      );
    });
    expect(screen.getByLabelText("Current 6-digit PIN")).toBeInTheDocument();
  });

  it("asks for an emailed code when the member has an account", async () => {
    mockSetMyPin.mockRejectedValue(apiError("email_code_required"));

    render(<MyPinForm tenantId="t1" hasPin={false} />);

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "222222" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(screen.getByLabelText("Confirmation code")).toBeInTheDocument();
    });
    // The code is requested — the member does not have to ask for it.
    expect(mockSendMyPinCode).toHaveBeenCalledWith("t1");
  });

  it("sends the emailed code with the change", async () => {
    // The first attempt has no code — the backend asks for one.
    mockSetMyPin.mockRejectedValueOnce(apiError("email_code_required"));

    render(<MyPinForm tenantId="t1" hasPin={false} />);

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "222222" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    // The backend asks for the code first.
    await waitFor(() => {
      expect(screen.getByLabelText("Confirmation code")).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText("Confirmation code"), {
      target: { value: "333333" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(mockSetMyPin).toHaveBeenCalledWith(
        "t1",
        "222222",
        undefined,
        "333333",
      );
    });
  });

  it("does not call the API with a PIN that is not six digits", () => {
    render(<MyPinForm tenantId="t1" hasPin={false} />);

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "12345" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    expect(screen.getByTestId("my-pin-error")).toHaveTextContent(
      "The PIN must be exactly 6 digits.",
    );
    expect(mockSetMyPin).not.toHaveBeenCalled();
  });
});
