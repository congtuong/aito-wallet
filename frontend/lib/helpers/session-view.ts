import type { UserResponse } from "@/lib/types/auth";

/**
 * What the stored session resolved to on this page load.
 *
 * `unavailable` is deliberately distinct from `anonymous`: the tokens are
 * still there, the API just could not confirm them (5xx, offline, timeout).
 * Treating that as "signed out" is what bounced people to /login during a
 * deploy even though their refresh token was alive; the UI shows a retry
 * instead and keeps the tokens.
 */
export type SessionView =
  | "checking"
  | "authenticated"
  | "anonymous"
  | "unavailable";

export function sessionView(auth: {
  hasCheckedSession: boolean;
  sessionUnavailable: boolean;
  user: UserResponse | null;
}): SessionView {
  if (!auth.hasCheckedSession) return "checking";
  if (auth.user) return "authenticated";
  return auth.sessionUnavailable ? "unavailable" : "anonymous";
}
