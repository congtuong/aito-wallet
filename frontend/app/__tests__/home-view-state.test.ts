/**
 * A cold load can have a stored session but no `token` cookie yet: the
 * server-rendered auth state says "anonymous" and React reuses it during
 * hydration. The landing page must wait for `hasCheckedSession`.
 */
import { describe, expect, test } from "bun:test";
import { homeViewState } from "../home-view-state";

const user = {
  id: "user-1",
  email: "an@example.com",
  name: "An",
} as Parameters<typeof homeViewState>[0]["user"];

describe("home view state", () => {
  test("a cold stored-session load without a cookie waits instead of landing", () => {
    expect(
      homeViewState({ hasCheckedSession: false, isLoading: false, user: null }),
    ).toBe("loading");
  });

  test("landing shows only after the client confirmed no session", () => {
    expect(
      homeViewState({ hasCheckedSession: true, isLoading: false, user: null }),
    ).toBe("landing");
  });

  test("a settled session is routed to the group picker", () => {
    expect(
      homeViewState({ hasCheckedSession: true, isLoading: false, user }),
    ).toBe("signed-in");
  });

  test("a failed check is a retry state, not the landing page", () => {
    expect(
      homeViewState({
        hasCheckedSession: true,
        isLoading: false,
        user: null,
        sessionUnavailable: true,
      }),
    ).toBe("unavailable");
  });
});
