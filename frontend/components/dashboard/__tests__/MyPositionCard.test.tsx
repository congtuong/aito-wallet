import { describe, expect, test, jest } from "bun:test";
import { render, screen } from "@testing-library/react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "dashboard.myPosition.title": "Your Position",
        "dashboard.myPosition.youOwe": "You owe",
        "dashboard.myPosition.youAreOwed": "You are owed",
        "dashboard.myPosition.allSettled": "You are all settled up.",
        "dashboard.myPosition.toReceive": "to receive",
        "dashboard.myPosition.toPay": "to pay",
      };
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("@/lib/api", () => ({
  formatVnd: (value: number) => `${value} VND`,
}));

import { MyPositionCard } from "../MyPositionCard";

describe("MyPositionCard", () => {
  test("renders a net debtor as a negative position", () => {
    const { container } = render(
      <MyPositionCard
        myRemainingAmount={40_000}
        myCredit={0}
        myNetPosition={-10_000}
      />,
    );

    expect(screen.getByText("You owe")).toBeInTheDocument();
    expect(container.textContent).toContain("-10000 VND");
  });

  test("renders zero net without a sign or debt breakdown", () => {
    const { container } = render(
      <MyPositionCard
        myRemainingAmount={0}
        myCredit={0}
        myNetPosition={0}
      />,
    );

    expect(screen.getByText("You are all settled up.")).toBeInTheDocument();
    expect(container.textContent).not.toContain("to pay");
  });

  test("renders a net creditor as a positive position", () => {
    const { container } = render(
      <MyPositionCard
        myRemainingAmount={40_000}
        myCredit={60_000}
        myNetPosition={60_000}
      />,
    );

    expect(screen.getByText("You are owed")).toBeInTheDocument();
    expect(container.textContent).toContain("+60000 VND");
  });
});
