import { describe, expect, jest, test } from "bun:test";
import { createRef } from "react";
import { render, screen } from "@testing-library/react";

jest.mock("@/components/parts/QuickActionExpenseForm", () => ({
  QuickActionExpenseForm: () => <div data-testid="expense-form" />,
}));
jest.mock("@/components/parts/QuickActionTopupForm", () => ({
  QuickActionTopupForm: () => <div data-testid="topup-form" />,
}));
jest.mock("@/components/parts/QuickActionTransferForm", () => ({
  QuickActionTransferForm: () => <div data-testid="transfer-form" />,
}));
jest.mock("@/components/parts/QuickActionMemberForm", () => ({
  QuickActionMemberForm: () => <div data-testid="member-form" />,
}));

import { QuickActionFormPanel } from "../QuickActionFormPanel";

function renderPanel() {
  return render(
    <QuickActionFormPanel
      activeAction="expense"
      tenantId="tenant-1"
      members={[]}
      currentMember={null}
      isMembersLoading={false}
      t={(key) => key}
      formsRef={createRef<HTMLDivElement>()}
      onSuccess={() => {}}
      onCancel={() => {}}
    />,
  );
}

describe("QuickActionFormPanel", () => {
  test("renders the form without a hidden initial state", () => {
    const { container } = renderPanel();
    const panel = container.firstElementChild as HTMLElement;

    // Regression: the panel used to start at `opacity-0 translate-y-4` and
    // only became visible through GSAP. With reduced motion the animation
    // never ran, leaving every quick-action form invisible.
    expect(panel.className).not.toContain("opacity-0");
    expect(panel.className).not.toContain("translate-y-4");
    expect(screen.getByTestId("expense-form")).toBeTruthy();
  });
});
