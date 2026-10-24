import { describe, expect, it } from "bun:test";

import { buildMemberPinLink } from "@/components/members/helpers/member-pin-link";

describe("buildMemberPinLink", () => {
  it("points at the tenant's PIN page with the share token and member id", () => {
    const link = buildMemberPinLink({
      origin: "https://courtpay.app",
      tenantId: "tenant-1",
      shareToken: "share-token-1",
      memberId: "member-1",
    });

    expect(link).toBe(
      "https://courtpay.app/t/tenant-1/share/pin?share_token=share-token-1&member_id=member-1",
    );
  });

  it("encodes the share token and the member id", () => {
    const link = buildMemberPinLink({
      origin: "https://courtpay.app",
      tenantId: "tenant-1",
      shareToken: "a b/c",
      memberId: "m&1",
    });

    expect(link).toContain("share_token=a+b%2Fc");
    expect(link).toContain("member_id=m%261");
  });

  it("drops a trailing slash from the origin", () => {
    const link = buildMemberPinLink({
      origin: "https://courtpay.app/",
      tenantId: "tenant-1",
      shareToken: "t",
      memberId: "m",
    });

    expect(link.startsWith("https://courtpay.app/t/tenant-1/share/pin?")).toBe(
      true,
    );
  });
});
