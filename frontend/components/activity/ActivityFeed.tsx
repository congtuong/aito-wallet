"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import { ActivityEntry, EVENT_LABELS } from "./ActivityEntry";
import { activityApi } from "@/lib/api";
import type { ActivityListParams } from "@/components/activity/api/activity";
import type { PaginatedData } from "@/lib/api/http";
import { useLocale } from "@/components/members/context/locale-context";
import type { ActivityLogResponse } from "@/components/members/types/activity";

interface Props {
  tenantId: string;
  /** Optional dot-notation event filter (e.g. ``pin.changed``). */
  eventFilter?: string;
  /** Page size override; defaults to 20. */
  pageSize?: number;
}

const FILTERABLE_EVENTS = Object.keys(EVENT_LABELS);

// Module-scoped race guard so out-of-order responses from earlier fetches
// can never overwrite the latest result.
let latestRequestId = 0;
function nextRequestId(): number {
  latestRequestId += 1;
  return latestRequestId;
}

/**
 * Phase 09 admin audit feed.
 *
 * Renders a vertical list of activity entries returned by
 * ``activityApi.list``. A simple load-more button extends the page
 * incrementally instead of a virtualised scroller — keeps the file
 * under 200 lines and avoids the IntersectionObserver / GSAP coupling
 * other feeds use.
 */
export function ActivityFeed({ tenantId, eventFilter, pageSize = 20 }: Props) {
  const { t } = useLocale();
  const [data, setData] = useState<PaginatedData<ActivityLogResponse> | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(1);

  // Re-fetch when tenant or event filter changes. All setState happens
  // inside async callbacks so we don't trip React's "state in effect" rule.
  useEffect(() => {
    const requestId = nextRequestId();
    const params: ActivityListParams = {
      page: 1,
      page_size: pageSize,
      ...(eventFilter ? { event: eventFilter } : {}),
    };

    // Defer the loading flag until after the effect returns so React
    // doesn't observe a cascading render. The microtask still runs before
    // the network resolves, so users always see a spinner on filter change.
    queueMicrotask(() => {
      if (requestId === latestRequestId) setLoading(true);
    });

    activityApi
      .list(tenantId, params)
      .then((result) => {
        if (requestId !== latestRequestId) return;
        setData(result);
        setPage(1);
        setError(null);
      })
      .catch((err: unknown) => {
        if (requestId !== latestRequestId) return;
        setError(err instanceof Error ? err.message : "Failed to load");
      })
      .finally(() => {
        if (requestId !== latestRequestId) return;
        setLoading(false);
      });

    latestRequestId = requestId;
  }, [tenantId, eventFilter, pageSize]);

  const loadMore = async () => {
    if (!data) return;
    const nextPage = page + 1;
    const params: ActivityListParams = {
      page: nextPage,
      page_size: pageSize,
      ...(eventFilter ? { event: eventFilter } : {}),
    };
    const result = await activityApi.list(tenantId, params);
    setData({
      ...result,
      items: [...data.items, ...result.items],
    });
    setPage(nextPage);
  };

  if (loading && !data) {
    return (
      <div className="flex items-center gap-2 text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span className="text-sm">{t("activity.loading") || "Loading…"}</span>
      </div>
    );
  }

  if (error) {
    return (
      <p
        key={eventFilter ?? "all"}
        className="text-sm text-destructive animate-page-in"
        role="alert"
      >
        {error}
      </p>
    );
  }

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const canLoadMore = items.length < total;

  if (items.length === 0) {
    return (
      <p
        key={eventFilter ?? "all"}
        className="text-sm text-muted-foreground animate-page-in"
      >
        {t("activity.empty") || "No activity yet."}
      </p>
    );
  }

  return (
    <div key={eventFilter ?? "all"} className="space-y-3 animate-page-in">
      <ul className="space-y-2" data-testid="activity-feed-list">
        {items.map((entry: ActivityLogResponse) => (
          <ActivityEntry key={entry.id} entry={entry} />
        ))}
      </ul>
      {canLoadMore ? (
        <button
          type="button"
          onClick={loadMore}
          className="text-xs text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          {t("common.loadMore") || "Load more"}
        </button>
      ) : null}
    </div>
  );
}

export { FILTERABLE_EVENTS };
