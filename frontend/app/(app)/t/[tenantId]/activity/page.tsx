"use client";

import { use, useState } from "react";

import {
  ActivityFeed,
  FILTERABLE_EVENTS,
} from "@/components/activity/ActivityFeed";
import { useLocale } from "@/components/members/context/locale-context";

/**
 * Phase 09 — Admin activity feed.
 *
 * Renders the ``ActivityFeed`` component with a simple event-type
 * filter. Filters are passed via the ``eventFilter`` prop so the feed
 * re-fetches on every change.
 */
export default function ActivityPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { t } = useLocale();
  const [eventFilter, setEventFilter] = useState<string | undefined>(undefined);

  // `t()` returns the key itself when a translation is missing, so the
  // fallback has to compare the result against the key to detect a miss.
  const label = (key: string, fallback: string) => {
    const value = t(key);
    return value === key ? fallback : value;
  };

  return (
    <div className="space-y-6 pb-20">
      <header className="space-y-0.5">
        <h1 className="text-2xl font-semibold tracking-tight">
          {label("activity.title", "Activity Log")}
        </h1>
        <p className="text-sm text-muted-foreground">
          {label("activity.subtitle", "Audit trail for tenant mutations.")}
        </p>
      </header>

      <div className="flex flex-wrap gap-2" data-testid="activity-filter-row">
        <FilterChip
          label={label("activity.filter.all", "All events")}
          active={eventFilter === undefined}
          onClick={() => setEventFilter(undefined)}
        />
        {FILTERABLE_EVENTS.map((event) => (
          <FilterChip
            key={event}
            label={label(`activity.filter.${event}`, event)}
            active={eventFilter === event}
            onClick={() => setEventFilter(event)}
          />
        ))}
      </div>

      <ActivityFeed tenantId={tenantId} eventFilter={eventFilter} />
    </div>
  );
}

interface FilterChipProps {
  label: string;
  active: boolean;
  onClick: () => void;
}

function FilterChip({ label, active, onClick }: FilterChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 h-7 rounded-full text-xs font-medium border transition-colors ${
        active
          ? "bg-primary text-primary-foreground border-primary"
          : "bg-card text-muted-foreground border-border hover:text-foreground"
      }`}
    >
      {label}
    </button>
  );
}
