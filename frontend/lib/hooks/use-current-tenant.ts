"use client";
import { useEffect, useState } from "react";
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
  // Tenant ids are UUIDs. Do not treat `/t/new` as a tenant.
  const tenantIdMatch = pathname.match(
    /^\/t\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/i,
  );
  const urlTenantId = tenantIdMatch ? tenantIdMatch[1] : undefined;

  const [storedTenantId, setStoredTenantId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    return getLastTenantId() || undefined;
  });

  // Keep storage in sync with URL. Deriving `tenantId` from `urlTenantId`
  // below already reflects URL changes in the same render; this effect only
  // updates the fallback state after commit (no setState during render).
  useEffect(() => {
    if (!urlTenantId) return;
    saveLastTenantId(urlTenantId);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setStoredTenantId((current) =>
      current === urlTenantId ? current : urlTenantId,
    );
  }, [urlTenantId]);

  return { urlTenantId, storedTenantId, tenantId: urlTenantId || storedTenantId };
}
