import { describe, expect, it } from "bun:test";

import { parseShareLink } from "@/lib/helpers/share-link";

describe("parseShareLink", () => {
  it("reads the tenant id and token out of a full share URL", () => {
    expect(
      parseShareLink(
        "http://localhost:3000/t/c0ab5593-e69d-4840-8ecc-d413b3a45b85/share?share_token=abc-123",
      ),
    ).toEqual({
      tenantId: "c0ab5593-e69d-4840-8ecc-d413b3a45b85",
      shareToken: "abc-123",
    });
  });

  it("accepts a path copied without the origin", () => {
    expect(parseShareLink("/t/tenant-1/share?share_token=tok")).toEqual({
      tenantId: "tenant-1",
      shareToken: "tok",
    });
  });

  it("rejects a share path with no token", () => {
    expect(parseShareLink("https://app.example.com/t/tenant-1/share")).toBeNull();
  });

  it("rejects an invite code so callers fall through to the code path", () => {
    expect(parseShareLink("AB12CD")).toBeNull();
  });

  it("rejects a non-share URL", () => {
    expect(parseShareLink("https://example.com/t/tenant-1/dashboard")).toBeNull();
  });
});
