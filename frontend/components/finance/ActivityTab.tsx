"use client";

import { useMemo, useState } from "react";
import {
  Activity as ActivityIcon,
  ClipboardList,
  Loader2,
  Receipt,
  ArrowDownLeft,
  ArrowRightLeft,
} from "lucide-react";
import { type FinanceTabState } from "@/components/finance/FinanceTabViews";
import { ActivityAllView } from "./parts/ActivityAllView";
import {
  type ActivityFilter,
  type ActivityFilterOption,
} from "./parts/ActivityFilterBar";
import { ActivitySelectedView } from "./parts/ActivitySelectedView";
import { useLocale } from "@/components/members/context/locale-context";

type Filter = ActivityFilter;

interface Props {
  s: FinanceTabState;
  /** Deep-link target, e.g. `?filter=transfers` from a debt request. */
  initialFilter?: Filter;
}

// Per-filter loading so the switcher feels snappy: only the first paint of
// each slice shows a spinner. Switches between already-loaded slices are
// instant.
function isSliceLoading(filter: Filter, s: FinanceTabState): boolean {
  const slice =
    filter === "expenses"
      ? s.expenses
      : filter === "payments"
        ? s.payments
        : filter === "transfers"
          ? s.transfers
          : filter === "audit"
            ? s.activities
            : null;
  return slice !== null && slice.loading && slice.items.length === 0;
}

// Aggregated activity surface — replaces the standalone Expenses / Payments /
// Transfers / Audit tabs with a single switcher. The page calls this once with
// the already-fetched finance data; we just slice what we show.
export function ActivityTab({ s, initialFilter = "all" }: Props) {
  const { t } = useLocale();
  const [filter, setFilter] = useState<Filter>(initialFilter);

  const filters: ActivityFilterOption[] = [
    { value: "all", label: t("finance.activity.filter.all"), icon: ActivityIcon },
    {
      value: "expenses",
      label: t("finance.activity.filter.expenses"),
      icon: Receipt,
    },
    {
      value: "payments",
      label: t("finance.activity.filter.payments"),
      icon: ArrowDownLeft,
    },
    {
      value: "transfers",
      label: t("finance.activity.filter.transfers"),
      icon: ArrowRightLeft,
    },
    {
      value: "audit",
      label: t("finance.activity.filter.audit"),
      icon: ClipboardList,
    },
  ];

  // Global counts so the user can see what they're filtering from even after
  // they pick a slice. `last24h` mirrors the History summary line.
  const totals = {
    expenses: s.expenses.items.length,
    payments: s.payments.items.length,
    transfers: s.transfers.items.length,
    audit: s.activities.items.length,
  };
  const totalCount =
    totals.expenses + totals.payments + totals.transfers + totals.audit;
  const last24h = useMemo(() => {
    // eslint-disable-next-line react-hooks/purity
    const now = Date.now();
    return s.activities.items.filter((a) => {
      if (!a?.created_at) return false;
      return now - new Date(a.created_at).getTime() < 24 * 3600 * 1000;
    }).length;
  }, [s.activities.items]);

  const isLoading = isSliceLoading(filter, s);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }

  // "All" view: chronological summary across the four streams. Kept lightweight
  // — numbers per slice, then a single tap drops into the dedicated view below.
  if (filter === "all") {
    return (
      <ActivityAllView
        t={t}
        intlLocale={s.intlLocale}
        filters={filters}
        counts={totals}
        totalCount={totalCount}
        last24h={last24h}
        active={filter}
        onChange={setFilter}
        recent={s.activities.items.slice(0, 6)}
      />
    );
  }

  return (
    <ActivitySelectedView
      filters={filters}
      active={filter}
      onChange={setFilter}
      s={s}
    />
  );
}
