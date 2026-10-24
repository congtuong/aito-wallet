"use client";

import { Badge } from "@/components/members/ui/badge";
import { useLocale } from "@/components/members/context/locale-context";
import type { EventListResponse } from "@/components/events/types/event";

// Map status -> variant + label key
const STATUS_MAP: Record<
  EventListResponse["status"],
  { variant: "default" | "secondary" | "outline" | "destructive"; key: string }
> = {
  open: { variant: "default", key: "events.status.open" },
  voting_closed: { variant: "secondary", key: "events.status.votingClosed" },
  converted: { variant: "outline", key: "events.status.converted" },
  cancelled: { variant: "destructive", key: "events.status.cancelled" },
};

export function EventStatusPill({
  status,
}: {
  status: EventListResponse["status"];
}) {
  const { t } = useLocale();
  const cfg = STATUS_MAP[status] ?? STATUS_MAP.open;
  return (
    <Badge
      variant={cfg.variant}
      className="rounded-md text-[10px] px-1.5 py-0 h-4 capitalize"
    >
      {t(cfg.key)}
    </Badge>
  );
}
