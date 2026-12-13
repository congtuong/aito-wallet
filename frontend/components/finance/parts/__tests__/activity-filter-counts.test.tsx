/**
 * Activity chips describe each list's whole size. Slices overlap (a verified
 * top-up is also a transfer), so every chip carries its own server total.
 */
import { describe, expect, jest, test } from "bun:test";
import { render, screen } from "@testing-library/react";
import {
  ArrowDownLeft,
  ArrowRightLeft,
  ClipboardList,
  Receipt,
} from "lucide-react";

import {
  ActivityFilterBar,
  type ActivityFilterOption,
} from "../ActivityFilterBar";

const filters: ActivityFilterOption[] = [
  { value: "expenses", label: "Expenses", icon: Receipt },
  { value: "payments", label: "Payments", icon: ArrowDownLeft },
  { value: "transfers", label: "Transfers", icon: ArrowRightLeft },
  { value: "audit", label: "Audit", icon: ClipboardList },
];

describe("ActivityFilterBar counts", () => {
  test("shows server totals per slice", () => {
    render(
      <ActivityFilterBar
        filters={filters}
        counts={{ expenses: 42, payments: 7, transfers: 9, audit: 5 }}
        active="expenses"
        onChange={jest.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: /Expenses/ })).toHaveTextContent(
      "42",
    );
    expect(screen.getByRole("button", { name: /Payments/ })).toHaveTextContent(
      "7",
    );
    expect(screen.getByRole("button", { name: /Transfers/ })).toHaveTextContent(
      "9",
    );
    expect(screen.getByRole("button", { name: /Audit/ })).toHaveTextContent("5");
  });
});
