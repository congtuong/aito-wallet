"use client";

import { useParams, usePathname } from "next/navigation";

import { SharePortalRoute } from "@/components/share/SharePortalRoute";
import { resolvePortalRoute } from "@/components/share/portal-view";

/**
 * Persistent shell for every `/share/<view>` route. Keeping the membership
 * check, data fetch, rail, and Copilot provider in this layout means tab
 * navigation only swaps the view content — no remount, no refetch, no blink.
 */
export default function SharePortalLayout() {
  const params = useParams<{ tenantId: string }>();
  const pathname = usePathname();
  // `/share/events/<id>` is a detail link: the catch-all still lands on the
  // events view, and the id opens that event's detail panel.
  const { view, eventId } = resolvePortalRoute(pathname);

  return (
    <SharePortalRoute
      tenantId={params.tenantId}
      view={view}
      initialEventId={eventId}
    />
  );
}
