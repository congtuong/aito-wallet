import { describe, expect, test } from "bun:test";
import { memberSurfaceRedirectPath } from "@/lib/helpers/member-surface";

describe("memberSurfaceRedirectPath", () => {
  test("a member opening /finance lands on the portal settle view", () => {
    expect(
      memberSurfaceRedirectPath(
        "tenant-1",
        "/t/tenant-1/finance",
        "member",
        true,
      ),
    ).toBe("/t/tenant-1/share/settle");
  });

  test("other member routes keep the share landing", () => {
    expect(
      memberSurfaceRedirectPath("tenant-1", "/t/tenant-1/members", "member", true),
    ).toBe("/t/tenant-1/share");
  });

  test("staff keep the management route they asked for", () => {
    for (const role of ["owner", "admin", "tenant_admin"]) {
      expect(
        memberSurfaceRedirectPath("tenant-1", "/t/tenant-1/finance", role, true),
      ).toBeNull();
    }
  });

  test("telegram linking stays reachable during onboarding", () => {
    expect(
      memberSurfaceRedirectPath(
        "tenant-1",
        "/t/tenant-1/telegram-link",
        "member",
        true,
      ),
    ).toBeNull();
  });

  test("nothing happens before the role is settled", () => {
    expect(
      memberSurfaceRedirectPath("tenant-1", "/t/tenant-1/finance", null, false),
    ).toBeNull();
  });
});
