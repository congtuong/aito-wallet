"use client";

import {
  ClipboardList,
  Loader2,
  Receipt,
  ArrowDownLeft,
  ArrowRightLeft,
} from "lucide-react";
import { type FinanceTabState } from "@/components/finance/FinanceTabViews";
import {
  type ActivityCounts,
  type ActivityFilter,
  type ActivityFilterOption,
} from "./parts/ActivityFilterBar";
import { ActivitySelectedView } from "./parts/ActivitySelectedView";
import { useLocale } from "@/components/members/context/locale-context";

type Filter = ActivityFilter;

interface Props {
  s: FinanceTabState;
  /** Selected slice; owned by the page so `?filter=` and charts can drive it. */
  filter: Filter;
  onFilterChange: (filter: Filter) => void;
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
          : s.activities;
  return slice.loading && slice.items.length === 0;
}

// Aggregated activity surface — replaces the standalone Expenses / Payments /
// Transfers / Audit tabs with a single switcher. The page calls this once with
// the already-fetched finance data; we just slice what we show.
export function ActivityTab({ s, filter, onFilterChange }: Props) {
  const { t } = useLocale();

  const filters: ActivityFilterOption[] = [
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

  // Server counts, so the overview describes the whole ledger instead of the
  // rows that happen to sit on the current page.
  // Slices overlap (a verified top-up is also a transfer), so there is no
  // meaningful "all records" sum. Each chip carries its own server total.
  const counts: ActivityCounts = {
    expenses: s.expenses.total,
    payments: s.payments.total,
    transfers: s.transfers.total,
    audit: s.activities.total,
  };

  if (isSliceLoading(filter, s)) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <ActivitySelectedView
      filters={filters}
      active={filter}
      onChange={onFilterChange}
      counts={counts}
      s={s}
    />
  );
}
