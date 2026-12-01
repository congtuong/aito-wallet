import { describe, expect, test } from "bun:test";

import type { MemberSlotSummary } from "@/components/cash-out/helpers/cash-out-helpers";
import { memberShareWithSlots, memberSlotsHeld } from "./portal-slots";

const t = (key: string, vars?: Record<string, string | number>) => {
  const dict: Record<string, string> = {
    "share.portal.yourShare": "Your share",
    "share.portal.yourShareSlots": "Your share · {{count}} slots",
    "share.portal.yourShareSlotsAcross":
      "Your share · {{count}} slots across {{items}} items",
    "share.portal.slotsHeld": "You hold {{count}} slots here",
    "share.portal.slotsHeldAcross":
      "You hold {{count}} slots across {{items}} items",
  };
  const template = dict[key] ?? key;
  return template.replace(/\{\{(\w+)\}\}/g, (_, name) =>
    String(vars?.[name] ?? ""),
  );
};

const summary = (slots: number, lines: number): MemberSlotSummary => ({
  slots,
  lines,
});

describe("portal slot labels", () => {
  test("single-line shares name the unit instead of a multiplier", () => {
    const label = memberShareWithSlots(summary(2, 1), t);
    expect(label).toBe("Your share · 2 slots");
    expect(label).not.toContain("×");
  });

  test("multi-line shares say how many items the slots span", () => {
    expect(memberShareWithSlots(summary(3, 2), t)).toBe(
      "Your share · 3 slots across 2 items",
    );
    expect(memberSlotsHeld(summary(3, 2), t)).toBe(
      "You hold 3 slots across 2 items",
    );
  });

  test("detail hint stays singular for one line", () => {
    expect(memberSlotsHeld(summary(2, 1), t)).toBe("You hold 2 slots here");
  });
});
