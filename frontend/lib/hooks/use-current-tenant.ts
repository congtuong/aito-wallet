"use client";
import { useEffect, useState, useRef } from "react";
import { usePathname } from "next/navigation";
import { getLastTenantId, saveLastTenantId } from "@/lib/context/storage";

// Single source of truth for resolving the active tenant id from URL + storage.
// URL takes precedence; storage is the fallback (and is updated on URL change).
export function useCurrentTenant(): {
  urlTenantId: string | undefined;
  storedTenantId: string | undefined;
  tenantId: string | undefined;
} {
  const pathname = usePathname();
  const tenantIdMatch = pathname.match(/^\/t\/([^/]+)/);
  const urlTenantId = tenantIdMatch ? tenantIdMatch[1] : undefined;

  const [storedTenantId, setStoredTenantId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    return getLastTenantId() || undefined;
  });

  // Keep storage in sync with URL.
  useEffect(() => {
    if (urlTenantId) saveLastTenantId(urlTenantId);
  }, [urlTenantId]);

  // Reflect URL changes immediately without waiting for the effect.
  if (urlTenantId && urlTenantId !== storedTenantId) {
    setStoredTenantId(urlTenantId);
  }

  return { urlTenantId, storedTenantId, tenantId: urlTenantId || storedTenantId };
}
