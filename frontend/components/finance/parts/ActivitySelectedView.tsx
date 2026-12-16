"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  HistoryView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import { TabTransition } from "@/components/motion/TabTransition";
import {
  ActivityFilterBar,
  type ActivityCounts,
  type ActivityFilter,
  type ActivityFilterOption,
} from "./ActivityFilterBar";

interface ActivitySelectedViewProps {
  filters: ActivityFilterOption[];
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
  counts: ActivityCounts;
  s: FinanceTabState;
  /** Selected slice has no rows yet and is still fetching. */
  loading?: boolean;
}

export function ActivitySelectedView({
  filters,
  active,
  onChange,
  counts,
  s,
  loading = false,
}: ActivitySelectedViewProps) {
  // Mount each slice only after its first visit, then keep it mounted behind
  // <Activity>. Switching filters no longer remounts the list, replays the
  // fade-in CSS animation, or loses the scroll position.
  const [visited, setVisited] = useState<ReadonlySet<ActivityFilter>>(
    () => new Set([active]),
  );
  if (!visited.has(active)) {
    const next = new Set(visited);
    next.add(active);
    setVisited(next);
  }

  return (
    <div className="space-y-4">
      <ActivityFilterBar
        filters={filters}
        active={active}
        onChange={onChange}
        counts={counts}
      />
      {loading ? (
        <div className="flex items-center justify-center py-10">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      ) : null}
      {visited.has("expenses") && (
        <TabTransition
          tabKey="expenses"
          active={!loading && active === "expenses"}
        >
          <ExpensesView s={s} />
        </TabTransition>
      )}
      {visited.has("payments") && (
        <TabTransition
          tabKey="payments"
          active={!loading && active === "payments"}
        >
          <PaymentsView s={s} />
        </TabTransition>
      )}
      {visited.has("transfers") && (
        <TabTransition
          tabKey="transfers"
          active={!loading && active === "transfers"}
        >
          <TransfersView s={s} />
        </TabTransition>
      )}
      {visited.has("audit") && (
        <TabTransition tabKey="audit" active={!loading && active === "audit"}>
          <HistoryView s={s} />
        </TabTransition>
      )}
    </div>
  );
}
