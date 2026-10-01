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
import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  HistoryView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import { useLocale } from "@/lib/locale-context";

type Filter = "all" | "expenses" | "payments" | "transfers" | "audit";

interface Props {
  s: FinanceTabState;
}

// Aggregated activity surface — replaces the standalone Expenses / Payments /
// Transfers / Audit tabs with a single switcher. The page calls this once with
// the already-fetched finance data; we just slice what we show.
export function ActivityTab({ s }: Props) {
  const { t } = useLocale();
  const [filter, setFilter] = useState<Filter>("all");

  const filters: Array<{ value: Filter; label: string; icon: typeof ActivityIcon }> = [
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

  // Per-filter loading so the switcher feels snappy: only the first paint of
  // each slice shows a spinner. Switches between already-loaded slices are
  // instant.
  const isLoading =
    (filter === "expenses" && s.expenses.loading && s.expenses.items.length === 0) ||
    (filter === "payments" && s.payments.loading && s.payments.items.length === 0) ||
    (filter === "transfers" && s.transfers.loading && s.transfers.items.length === 0) ||
    (filter === "audit" && s.activities.loading && s.activities.items.length === 0);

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
      <div className="space-y-4">
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          <ActivityIcon className="h-3.5 w-3.5" />
          <span>
            {t("finance.activity.summary.total", { count: totalCount })}
          </span>
          {last24h > 0 && (
            <>
              <span className="h-3 w-px bg-border" />
              <span className="text-foreground font-medium">
                {t("finance.history.summary.last24h", { count: last24h })}
              </span>
            </>
          )}
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {filters
            .filter((f) => f.value !== "all")
            .map((f) => {
              const Icon = f.icon;
              const count = totals[f.value as keyof typeof totals] ?? 0;
              const empty = count === 0;
              return (
                <button
                  key={f.value}
                  type="button"
                  onClick={() => setFilter(f.value)}
                  className={`text-left rounded-xl border border-border bg-card p-4 transition-colors hover:border-primary/40 ${
                    empty ? "opacity-70" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground truncate">
                        {f.label}
                      </p>
                      <p className="text-xl font-semibold tabular-nums mt-1">
                        {count}
                      </p>
                    </div>
                    <div className="h-9 w-9 rounded-lg bg-muted text-muted-foreground flex items-center justify-center shrink-0">
                      <Icon className="h-4 w-4" />
                    </div>
                  </div>
                  <p className="text-[10px] text-muted-foreground mt-2">
                    {empty
                      ? t("finance.activity.empty")
                      : t("finance.activity.open")}
                  </p>
                </button>
              );
            })}
        </div>
        <FilterBar
          filters={filters}
          active={filter}
          onChange={setFilter}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <FilterBar filters={filters} active={filter} onChange={setFilter} />
      {filter === "expenses" && <ExpensesView s={s} />}
      {filter === "payments" && <PaymentsView s={s} />}
      {filter === "transfers" && <TransfersView s={s} />}
      {filter === "audit" && <HistoryView s={s} />}
    </div>
  );
}

function FilterBar({
  filters,
  active,
  onChange,
}: {
  filters: Array<{ value: Filter; label: string; icon: typeof ActivityIcon }>;
  active: Filter;
  onChange: (v: Filter) => void;
}) {
  return (
    <div className="inline-flex items-center gap-1 p-1 rounded-xl border border-border bg-muted/40 w-full sm:w-fit overflow-x-auto">
      {filters.map((f) => {
        const Icon = f.icon;
        const selected = active === f.value;
        return (
          <button
            key={f.value}
            type="button"
            onClick={() => onChange(f.value)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap ${
              selected
                ? "bg-card text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {f.label}
          </button>
        );
      })}
    </div>
  );
}
