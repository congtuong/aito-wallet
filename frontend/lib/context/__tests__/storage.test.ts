import { describe, expect, it, beforeEach } from "bun:test";

import {
  clearPendingClaim,
  getPendingClaim,
  PENDING_CLAIM_TTL_MS,
  savePendingClaim,
} from "../storage";

describe("pending claim storage", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("round-trips a claim", () => {
    savePendingClaim({
      phone: "0912345678",
      name: "Bob",
      tenantId: "tenant-1",
    });

    const claim = getPendingClaim();
    expect(claim?.phone).toBe("0912345678");
    expect(claim?.name).toBe("Bob");
    expect(claim?.tenantId).toBe("tenant-1");
  });

  it("returns null when there is no claim", () => {
    expect(getPendingClaim()).toBeNull();
  });

  it("drops a claim once it is cleared", () => {
    savePendingClaim({ phone: "0912345678", name: "Bob", tenantId: "t-1" });
    clearPendingClaim();
    expect(getPendingClaim()).toBeNull();
  });

  it("drops an expired claim", () => {
    // A sign-in that was abandoned must not prefill a later signup.
    savePendingClaim({ phone: "0912345678", name: "Bob", tenantId: "t-1" });
    const raw = localStorage.getItem("courtpay_pending_claim");
    expect(raw).not.toBeNull();
    const parsed = JSON.parse(raw as string);
    localStorage.setItem(
      "courtpay_pending_claim",
      JSON.stringify({ ...parsed, savedAt: Date.now() - PENDING_CLAIM_TTL_MS - 1 }),
    );

    expect(getPendingClaim()).toBeNull();
  });

  it("drops a corrupt claim instead of throwing", () => {
    localStorage.setItem("courtpay_pending_claim", "not-json");
    expect(getPendingClaim()).toBeNull();
  });
});
