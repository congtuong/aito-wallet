"use client";

import { useParams, usePathname } from "next/navigation";

import { SharePortalRoute } from "@/components/share/SharePortalRoute";
import type { PortalView } from "@/components/share/parts/PortalNav";

const VIEWS: Record<string, PortalView> = {
  overview: "overview",
  expenses: "expenses",
  payments: "payments",
  settle: "settle",
  events: "events",
  members: "members",
  notifications: "notifications",
};

/**
 * Persistent shell for every `/share/<view>` route. Keeping the membership
 * check, data fetch, rail, and Copilot provider in this layout means tab
 * navigation only swaps the view content — no remount, no refetch, no blink.
 */
export default function SharePortalLayout() {
  const params = useParams<{ tenantId: string }>();
  const pathname = usePathname();
  const segment = pathname.split("/").filter(Boolean).pop() ?? "overview";
  // `/share/events/<id>` is a detail link: the catch-all still lands on the
  // events view instead of falling back to overview.
  const isEventDetail = pathname.includes("/share/events/");
  const view = isEventDetail ? "events" : (VIEWS[segment] ?? "overview");

  return <SharePortalRoute tenantId={params.tenantId} view={view} />;
}
