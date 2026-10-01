"use client";

/**
 * Redirect stub: /join/qr → /onboard (preserving query).
 * Kept as a backwards-compatible entry point for QR share-token deep links.
 */
import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";

export default function JoinQrRedirect() {
  const router = useRouter();
  const params = useSearchParams();

  useEffect(() => {
    const qs = params.toString();
    const target = qs ? `/onboard?${qs}` : "/onboard";
    router.replace(target);
  }, [router, params]);

  return null;
}
