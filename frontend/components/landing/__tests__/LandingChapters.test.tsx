import { beforeEach, mock as localeMock } from "bun:test";
import { createTranslator, type AppLocale } from "@/lib/i18n";

let testLocale: AppLocale = "vi";
localeMock.module("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ locale: testLocale, t: createTranslator(testLocale), setLocale() {} }),
}));
beforeEach(() => { testLocale = "vi"; });

import { describe, expect, it } from "bun:test";
import { render, screen, within } from "@testing-library/react";
import { LandingChapters, ProofChapter, proofBill, proofCosts, proofMembers } from "../LandingChapters";

const t = createTranslator("vi");

describe("LandingChapters", () => {
  it("renders centered BeerClinkScene and emotional social gathering copy", () => {
    const { container } = render(<ProofChapter />);

    // Centered beer clink stage
    expect(container.querySelector(".proof-beer-stage")).toBeInTheDocument();
    expect(container.querySelector(".beer-scene-root")).toBeInTheDocument();

    // Message copy
    expect(screen.getByRole("heading", { name: /Một người ứng.*Cả hội cùng chia/ })).toBeInTheDocument();
    expect(screen.getByText("Công nợ rõ ràng, cuộc vui trọn vẹn.")).toBeInTheDocument();
    expect(screen.getByText(t("landing.proof.upfront"))).toBeInTheDocument();
    expect(screen.getByText("Chia đúng phần")).toBeInTheDocument();
    expect(screen.getByText("Tan cuộc là xong")).toBeInTheDocument();

    // Exported proof data consistency
    const totalCosts = proofCosts.reduce((sum, item) => sum + item.amount, 0);
    expect(totalCosts).toBe(proofBill.total);
    expect(proofBill.share * proofBill.memberCount).toBe(proofBill.total);
    expect(proofMembers).toHaveLength(8);
  });
  it("offers actual FAQ answers and a guest registration CTA", () => {
    const { container } = render(<LandingChapters />);
    expect(container.querySelectorAll(".h-panel")).toHaveLength(5);
    expect(container.querySelectorAll("details")).toHaveLength(4);
    expect(screen.getByText("Người trong nhóm có cần tạo tài khoản?")).toBeInTheDocument();
    expect(within(container).getByRole("link", { name: "Tạo ví nhóm" })).toHaveAttribute("href", "/register");
  });
  it("routes an authenticated visitor to group setup", () => {
    const { container } = render(<LandingChapters user={{ id: 1 }} />);
    expect(within(container).getByRole("link", { name: "Tạo ví nhóm" })).toHaveAttribute("href", "/t/new");
  });
});


it("renders every chapter and FAQ in English", () => {
  testLocale = "en";
  const { container } = render(<LandingChapters />);
  expect(screen.getByText("Does everyone need an account?")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Create a group wallet" })).toHaveAttribute("href", "/register");
  expect(container.textContent).toContain("Receipt scanner");
  expect(container.textContent).not.toContain("Người trong nhóm");
});
