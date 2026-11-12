import { describe, it, expect } from "bun:test";
import {
  statusLabel,
  statusTone,
  statusPresentation,
  activityEntityLabel,
} from "../finance-status";

describe("statusLabel", () => {
  it("maps cashout enums to friendly labels", () => {
    expect(statusLabel("pending_approval", "cashout")).toBe("Awaiting approval");
    expect(statusLabel("open", "cashout")).toBe("Open");
    expect(statusLabel("closed", "cashout")).toBe("Closed");
    expect(statusLabel("cancelled", "cashout")).toBe("Cancelled");
  });

  it("maps payment enums", () => {
    expect(statusLabel("completed", "payment")).toBe("Verified");
    expect(statusLabel("pending", "payment")).toBe("Pending");
    expect(statusLabel("rejected", "payment")).toBe("Rejected");
  });

  it("maps transfer enums", () => {
    expect(statusLabel("progressing", "transfer")).toBe("In review");
    expect(statusLabel("completed", "transfer")).toBe("Completed");
  });

  it("maps batch enums", () => {
    expect(statusLabel("paid", "batch")).toBe("Paid");
  });

  it("maps activity log actions", () => {
    expect(statusLabel("CREATE_CASH_OUT", "activity")).toBe("Created expense");
    expect(statusLabel("VERIFY_PAYMENT", "activity")).toBe("Verified payment");
    expect(statusLabel("CLOSE_SETTLEMENT", "activity")).toBe("Closed settlement");
  });

  it("humanizes unknown enums", () => {
    expect(statusLabel("WEIRD_THING_HAPPENED", "activity")).toBe("Weird Thing Happened");
  });

  it("returns em-dash for null/empty", () => {
    expect(statusLabel(null, "cashout")).toBe("—");
    expect(statusLabel(undefined, "transfer")).toBe("—");
  });
});

describe("statusTone", () => {
  it("returns amber for pending", () => {
    expect(statusTone("pending", "transfer")).toContain("amber");
  });
  it("returns emerald for completed", () => {
    expect(statusTone("completed", "transfer")).toContain("emerald");
  });
  it("returns primary for progressing", () => {
    expect(statusTone("progressing", "transfer")).toContain("primary");
  });
  it("returns destructive for cancelled/rejected", () => {
    expect(statusTone("cancelled", "cashout")).toContain("destructive");
    expect(statusTone("rejected", "payment")).toContain("destructive");
  });
  it("falls back to slate for unknown", () => {
    expect(statusTone("nonsense", "transfer")).toContain("slate");
  });
});

describe("statusPresentation", () => {
  it("bundles label and tone together", () => {
    expect(statusPresentation("completed", "transfer")).toEqual({
      label: "Completed",
      tone: expect.stringContaining("emerald") as string,
    });
  });
});

describe("activityEntityLabel", () => {
  it("maps known entity types", () => {
    expect(activityEntityLabel("cash_out")).toBe("Expense");
    expect(activityEntityLabel("transfer")).toBe("Transfer");
    expect(activityEntityLabel("settlement")).toBe("Settlement");
  });
  it("snake_case fallback", () => {
    expect(activityEntityLabel("deep_sea_creature")).toBe("deep sea creature");
  });
  it("returns em-dash for empty", () => {
    expect(activityEntityLabel(null)).toBe("—");
    expect(activityEntityLabel(undefined)).toBe("—");
  });
});
