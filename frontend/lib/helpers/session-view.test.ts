import { describe, expect, it } from "bun:test";

import { sessionView } from "./session-view";

const user = { id: "user-1" } as Parameters<typeof sessionView>[0]["user"];

describe("session view", () => {
  it("is checking until the stored session is settled", () => {
    expect(
      sessionView({
        hasCheckedSession: false,
        sessionUnavailable: false,
        user: null,
      }),
    ).toBe("checking");
  });

  it("is authenticated when the check returned a user", () => {
    expect(
      sessionView({
        hasCheckedSession: true,
        sessionUnavailable: false,
        user,
      }),
    ).toBe("authenticated");
  });

  it("is anonymous only when the check found no session", () => {
    expect(
      sessionView({
        hasCheckedSession: true,
        sessionUnavailable: false,
        user: null,
      }),
    ).toBe("anonymous");
  });

  it("is unavailable — not anonymous — when the check itself failed", () => {
    expect(
      sessionView({
        hasCheckedSession: true,
        sessionUnavailable: true,
        user: null,
      }),
    ).toBe("unavailable");
  });
});
