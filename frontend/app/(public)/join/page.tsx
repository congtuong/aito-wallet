"use client";

/**
 * Redirect stub: /join → /onboard (preserving query).
 * Kept as a backwards-compatible entry point so any external links
 * to the legacy invite-code URL still resolve to the unified wizard.
 */
import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

export default function JoinRedirect() {
  const router = useRouter();
  const params = useSearchParams();

  useEffect(() => {
    const qs = params.toString();
    const target = qs ? `/onboard?${qs}` : "/onboard";
    router.replace(target);
  }, [router, params]);

  return null;
}
