/**
 * Slot counts must survive into the read-only views.
 *
 * The create form lets a member take two slots, so after creation the detail
 * views must still explain why that member's share is weighted.
 */
import { describe, expect, test } from "bun:test";

import { render, screen, within } from "@testing-library/react";

import { CashOutLineItemsCard } from "../CashOutLineItemsCard";
import { CashOutParticipantsCard } from "../CashOutParticipantsCard";
import { formatVnd } from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";

const t = (key: string, vars?: Record<string, string | number>) => {
  const dict: Record<string, string> = {
    "cashOut.detail.slotCount": "Slots: {{count}}",
    "cashOut.detail.slots": "{{count}} slots",
    "cashOut.detail.slotsAcross": "{{count}} slots across {{items}} items",
    "cashOut.detail.extraSlots": "Extra slots: {{count}}",
    "cashOut.detail.invoiceDetails": "Invoice Details",
    "cashOut.detail.splitAmong": "Split among:",
    "cashOut.detail.participants": "Participants",
    "common.unknown": "Unknown",
  };
  const template = dict[key] ?? key;
  return template.replace(/\{\{(\w+)\}\}/g, (_, name) =>
    String(vars?.[name] ?? ""),
  );
};

const cashOut: CashOutResponse = {
  id: "cashout-1",
  tenant_id: "tenant-1",
  created_by: "member-a",
  paid_by: "member-a",
  title: "Saturday court",
  category: "booking",
  total_amount: 300_000,
  discount_amount: 0,
  status: "closed",
  line_items: [
    {
      id: "line-1",
      cash_out_id: "cashout-1",
      description: "Court",
      quantity: 1,
      unit_price: 300_000,
      discount_amount: 0,
      amount: 300_000,
      sort_order: 0,
      created_at: "2026-12-01T09:00:00Z",
      splits: [
        {
          id: "split-a",
          cash_out_line_item_id: "line-1",
          member_id: "member-a",
          share_amount: 200_000,
          slot_count: 2,
          created_at: "2026-12-01T09:00:00Z",
        },
        {
          id: "split-b",
          cash_out_line_item_id: "line-1",
          member_id: "member-b",
          share_amount: 100_000,
          slot_count: 1,
          created_at: "2026-12-01T09:00:00Z",
        },
      ],
    },
  ],
  approvals: [],
  approvals_required: 0,
  approvals_count: 0,
  rejections_count: 0,
  created_at: "2026-12-01T09:00:00Z",
};

const members = [
  { id: "member-a", name: "An" },
  { id: "member-b", name: "Binh" },
] as unknown as MemberResponse[];

describe("cash-out slot display", () => {
  test("invoice badges keep the slot count of a weighted split", () => {
    render(
      <CashOutLineItemsCard
        lineItems={cashOut.line_items}
        getMemberName={(id) => (id === "member-a" ? "An" : "Binh")}
        t={t}
      />,
    );

    // The invoice sheet spells each participant's share out, not a multiplier.
    const anRow = screen.getByTestId("line-split-split-a");
    expect(within(anRow).getByText("An")).not.toBeNull();
    expect(within(anRow).getByText(formatVnd(200_000))).not.toBeNull();
    expect(within(anRow).queryByText(formatVnd(100_000))).toBeNull();

    const binhRow = screen.getByTestId("line-split-split-b");
    expect(within(binhRow).getByText("Binh")).not.toBeNull();
    expect(within(binhRow).getByText(formatVnd(100_000))).not.toBeNull();
    expect(within(binhRow).queryByText(formatVnd(200_000))).toBeNull();

    expect(within(anRow).getByText("2 slots")).not.toBeNull();
    expect(within(anRow).getByTitle("Slots: 2")).not.toBeNull();
    expect(screen.getByText("3 slots")).not.toBeNull();
    expect(screen.queryByText("×2")).toBeNull();
    // The single-slot participant stays uncluttered.
    expect(screen.queryByTitle("Slots: 1")).toBeNull();
  });

  test("participants card flags members holding extra slots", () => {
    render(
      <CashOutParticipantsCard cashOut={cashOut} members={members} t={t} />,
    );

    expect(screen.getByText("2 slots")).not.toBeNull();
    expect(screen.getByTitle("Extra slots: 1")).not.toBeNull();
  });

  test("multi-line slots are not presented as one multiplier", () => {
    const multiLine: CashOutResponse = {
      ...cashOut,
      total_amount: 360_000,
      line_items: [
        ...cashOut.line_items,
        {
          id: "line-2",
          cash_out_id: "cashout-1",
          description: "Shuttles",
          quantity: 1,
          unit_price: 60_000,
          discount_amount: 0,
          amount: 60_000,
          sort_order: 1,
          created_at: "2026-12-01T09:00:00Z",
          splits: [
            {
              id: "split-c",
              cash_out_line_item_id: "line-2",
              member_id: "member-a",
              share_amount: 30_000,
              slot_count: 1,
              created_at: "2026-12-01T09:00:00Z",
            },
            {
              id: "split-d",
              cash_out_line_item_id: "line-2",
              member_id: "member-b",
              share_amount: 30_000,
              slot_count: 1,
              created_at: "2026-12-01T09:00:00Z",
            },
          ],
        },
      ],
    };

    render(
      <CashOutParticipantsCard cashOut={multiLine} members={members} t={t} />,
    );

    expect(screen.getByText("3 slots across 2 items")).not.toBeNull();
    expect(screen.queryByText("×3")).toBeNull();
  });
});
