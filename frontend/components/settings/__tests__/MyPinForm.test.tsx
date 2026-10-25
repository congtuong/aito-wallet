import { describe, it, expect, jest, beforeEach, afterEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockSetMyPin = jest.fn();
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

  beforeEach(() => {
    jest.clearAllMocks();
    mockSetMyPin.mockResolvedValue({ ok: true });
    memberApi.setMyPin = mockSetMyPin as unknown as typeof memberApi.setMyPin;
  });

  afterEach(() => {
    memberApi.setMyPin = originalSetMyPin;
  });

  it("sets a PIN for the first time without asking for the current one", async () => {
    render(<MyPinForm tenantId="t1" hasPin={false} />);

    expect(screen.queryByLabelText("Current 6-digit PIN")).toBeNull();

    fireEvent.change(screen.getByLabelText("New 6-digit PIN"), {
      target: { value: "123456" },
    });
    fireEvent.click(screen.getByTestId("my-pin-save"));

    await waitFor(() => {
      expect(mockSetMyPin).toHaveBeenCalledWith("t1", "123456", undefined);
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
      expect(mockSetMyPin).toHaveBeenCalledWith("t1", "222222", "111111");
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
