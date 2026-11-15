import type { UserResponse } from "@/lib/types/auth";

export type HomeViewState = "loading" | "landing" | "signed-in";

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
}): HomeViewState {
  if (!auth.hasCheckedSession || auth.isLoading) return "loading";
  return auth.user ? "signed-in" : "landing";
}
