import { describe, expect, test, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockPreview = jest.fn();
const mockRun = jest.fn();

jest.mock("next/navigation", () => ({
  useParams: () => ({ token: "tok-1" }),
}));

jest.mock("@/lib/api/actions", () => ({
  actionApi: {
    preview: (...args: unknown[]) => mockPreview(...args),
    run: (...args: unknown[]) => mockRun(...args),
  },
}));

jest.mock("@/lib/api/http", () => ({
  ApiError: class ApiError extends Error {},
}));

import ActionPage from "../page";

const PREVIEW = {
  target_type: "event",
  title: "Sự kiện mới: Court night",
  message: "Minh vừa tạo sự kiện Court night.",
  member_name: "Lan",
  description: "Xác nhận bạn sẽ có mặt. Không cần chuyển tiền.",
  expires_at: "2026-12-18T00:00:00Z",
};

describe("ActionPage", () => {
  beforeEach(() => {
    mockPreview.mockReset();
    mockRun.mockReset();
  });

  test("a join link shows Tham gia and records the RSVP", async () => {
    mockPreview.mockResolvedValue({ ...PREVIEW, action: "join" });
    mockRun.mockResolvedValue({ target_status: "open", decision: "yes" });

    render(<ActionPage />);

    const button = await screen.findByRole("button", { name: "Tham gia" });
    expect(screen.getByText(PREVIEW.description)).toBeTruthy();
    fireEvent.click(button);

    await waitFor(() => expect(mockRun).toHaveBeenCalledWith("tok-1"));
    expect(
      await screen.findByText("Đã ghi nhận. Bạn có thể đóng trang này."),
    ).toBeTruthy();
  });

  test("a decline link shows Từ chối", async () => {
    mockPreview.mockResolvedValue({ ...PREVIEW, action: "decline" });

    render(<ActionPage />);

    expect(await screen.findByRole("button", { name: "Từ chối" })).toBeTruthy();
  });
});
