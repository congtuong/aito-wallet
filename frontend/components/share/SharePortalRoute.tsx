"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { useAuth } from "@/components/cash-out/context/auth";
import { memberApi } from "@/lib/api";
import { isStaffRole } from "@/lib/helpers/roles";
import type { MemberMeResponse } from "@/components/members/types/member";
import { MemberPortal } from "./MemberPortal";
import type { PortalView } from "./parts/PortalNav";

/**
 * Guard + portal mount for the `/share/<view>` routes. The root `/share`
 * page keeps the invite landing for visitors and staff; every portal tab
 * lives on its own route and lands here.
 */
export function SharePortalRoute({
  tenantId,
  view,
  initialEventId,
}: {
  tenantId: string;
  view: PortalView;
  initialEventId?: string | null;
}) {
  const { user, hasCheckedSession } = useAuth();
  const router = useRouter();
  const [membership, setMembership] = useState<MemberMeResponse | null>(null);
  const [loadedFor, setLoadedFor] = useState<string | null>(null);

  const userId = user?.id ?? null;
  const isLoading = !hasCheckedSession || loadedFor !== userId;

  useEffect(() => {
    if (!hasCheckedSession) return;
    let cancelled = false;

    async function load() {
      if (!user) {
        if (!cancelled) setLoadedFor(null);
        return;
      }
      try {
        // `/members/me` is itself the membership check: it 404s when the
        // caller is not in this tenant. No need for a sequential tenant list.
        const me = await memberApi.me(tenantId);
        if (!cancelled) setMembership(me);
      } catch {
        if (!cancelled) setMembership(null);
      } finally {
        if (!cancelled) setLoadedFor(user.id);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [hasCheckedSession, tenantId, user]);

  useEffect(() => {
    if (isLoading) return;
    if (!user || !membership) {
      router.replace(`/t/${tenantId}/share`);
      return;
    }
    if (isStaffRole(membership.role)) {
      router.replace(`/t/${tenantId}/dashboard`);
    }
  }, [isLoading, user, membership, router, tenantId]);

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (!user || !membership || isStaffRole(membership.role)) {
    return null;
  }

  return (
    <MemberPortal
      tenantId={tenantId}
      member={membership}
      initialView={view}
      initialEventId={initialEventId ?? null}
    />
  );
}
