import { beforeEach, mock as localeMock } from "bun:test";
import { createTranslator, type AppLocale } from "@/lib/i18n";

let testLocale: AppLocale = "vi";
localeMock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: testLocale, t: createTranslator(testLocale), setLocale() {} }),
}));
beforeEach(() => { testLocale = "vi"; });

import { describe, it, expect } from "bun:test";
import { render, screen, within } from "@testing-library/react";
import { HandoffChatPanel, handoffBill, handoffMembers } from "../HandoffChatPanel";
import { formatVnd } from "@/lib/api";

const t = createTranslator("vi");

describe("HandoffChatPanel", () => {
  it("shows the host bill and requests only one member's share", () => {
    const { container } = render(<HandoffChatPanel />);
    expect(screen.getByText("CourtPay Bot")).toBeInTheDocument();
    expect(screen.queryByText("Minh họa")).not.toBeInTheDocument();
    expect(
      screen.getByText(
        t("landing.chat.hostAmount", { amount: formatVnd(handoffBill.total) }),
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Chia đều cho 8 người")).toBeInTheDocument();
    expect(
      screen.getByRole("img", {
        name: t("landing.chat.qrLabel", {
          name: "Minh",
          amount: formatVnd(handoffBill.share),
        }),
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Mình chuyển rồi nhé")).toBeInTheDocument();
    expect(screen.getByText(`Đã nhận ${formatVnd(handoffBill.share)} từ Minh`)).toBeInTheDocument();
    const rotor = container.querySelector(".handoff-rotor");
    expect(rotor?.className).toContain("[transform-style:preserve-3d]");
    expect(rotor?.className).not.toContain("overflow-hidden");
    expect(container.querySelector(".handoff-face-front")?.className).toContain("[backface-visibility:hidden]");
    expect(container.querySelector(".handoff-face-back")?.className).toContain("[transform:rotateY(180deg)]");
  });

  it("lists eight paid shares which reconcile to the host bill", () => {
    render(<HandoffChatPanel />);
    expect(screen.getByText("Đã chốt sổ!")).toBeInTheDocument();
    expect(screen.getByText("8/8 đã thanh toán")).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Danh sách thành viên đã thanh toán" });
    const rows = within(list).getAllByRole("listitem");
    expect(rows).toHaveLength(handoffBill.memberCount);
    handoffMembers.forEach((name, index) => {
      expect(rows[index].textContent).toContain(name);
      expect(rows[index].textContent).toContain(formatVnd(handoffBill.share));
      expect(rows[index].querySelector(".handoff-member-check")).not.toBeNull();
    });
    expect(handoffBill.share * rows.length).toBe(handoffBill.total);
  });
});


it("renders payment messages and accessible QR labels in English", () => {
  testLocale = "en";
  render(<HandoffChatPanel />);
  expect(screen.getByText(`Host paid ${formatVnd(handoffBill.total)} upfront`)).toBeInTheDocument();
  expect(screen.getByRole("img", { name: `QR code for Minh's share: ${formatVnd(handoffBill.share)}` })).toBeInTheDocument();
  expect(screen.getByText("I've sent the payment")).toBeInTheDocument();
  expect(screen.getByText("All settled!")).toBeInTheDocument();
});
