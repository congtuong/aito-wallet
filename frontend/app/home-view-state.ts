import type { UserResponse } from "@/lib/types/auth";

export type HomeViewState = "loading" | "landing" | "signed-in" | "unavailable";

/**
 * Which home surface can be rendered safely.
 *
 * During hydration the server-rendered auth state says "anonymous" because
 * it cannot read localStorage; `hasCheckedSession` is the client's signal
 * that the stored session has actually been checked. Until then, a cold
 * load must show the loader, not the landing page.
 */
export function homeViewState(auth: {
  hasCheckedSession: boolean;
  isLoading: boolean;
  user: UserResponse | null;
  sessionUnavailable?: boolean;
}): HomeViewState {
  if (!auth.hasCheckedSession || auth.isLoading) return "loading";
  if (auth.user) return "signed-in";
  // The check itself failed: the tokens are still stored, so landing on the
  // marketing page (or worse, a login form) would be wrong.
  return auth.sessionUnavailable ? "unavailable" : "landing";
}
