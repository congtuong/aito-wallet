"use client";

import { useState } from "react";

import { EventsCalendar } from "@/components/events/EventsCalendar";
import { useLocale } from "@/components/members/context/locale-context";
import { useEventsByMonth } from "@/lib/hooks/use-events-by-month";
import type { EventListResponse } from "@/components/events/types/event";

export function PortalCalendar({
  tenantId,
  refreshKey,
  onEventClick,
}: {
  tenantId: string;
  refreshKey: number;
  onEventClick: (event: EventListResponse) => void;
}) {
  const { t, locale } = useLocale();
  const [monthAnchor, setMonthAnchor] = useState<Date>(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  const { events, isLoading } = useEventsByMonth(
    tenantId,
    monthAnchor,
    null,
    refreshKey,
  );

  return (
    <section className="duo-glass mt-4 rounded-[var(--duo-radius)] p-4 md:p-5">
      <div className="mb-3">
        <h2 className="text-xs font-medium text-muted-foreground">
          {t("share.portal.calendar")}
        </h2>
        <p className="text-[11px] text-muted-foreground">
          {t("share.portal.calendarHint")}
        </p>
      </div>
      <EventsCalendar
        tenantId={tenantId}
        locale={locale}
        monthAnchor={monthAnchor}
        onMonthChange={setMonthAnchor}
        events={events}
        loading={isLoading}
        onEventClick={onEventClick}
      />
    </section>
  );
}
