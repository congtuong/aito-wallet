"use client";

import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  HistoryView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import {
  ActivityFilterBar,
  type ActivityFilter,
  type ActivityFilterOption,
} from "./ActivityFilterBar";

interface ActivitySelectedViewProps {
  filters: ActivityFilterOption[];
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
  s: FinanceTabState;
}

export function ActivitySelectedView({
  filters,
  active,
  onChange,
  s,
}: ActivitySelectedViewProps) {
  return (
    <div className="space-y-4">
      <ActivityFilterBar filters={filters} active={active} onChange={onChange} />
      {active === "expenses" && <ExpensesView s={s} />}
      {active === "payments" && <PaymentsView s={s} />}
      {active === "transfers" && <TransfersView s={s} />}
      {active === "audit" && <HistoryView s={s} />}
    </div>
  );
}
