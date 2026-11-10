"use client";

import { useMemo } from "react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useLocale } from "@/components/members/context/locale-context";
import {
  DAYS_WINDOW,
  buildCategoryData,
  buildColumnData,
  buildCreditData,
  buildPieData,
} from "@/components/dashboard/parts/dashboard-chart-data";
import { DashboardDonutCard } from "@/components/dashboard/parts/DashboardDonutCard";
import { DashboardCategoryBar } from "@/components/dashboard/parts/DashboardCategoryBar";
import { DashboardCreditChart } from "@/components/dashboard/parts/DashboardCreditChart";
import { DashboardDebtDailyChart } from "@/components/dashboard/parts/DashboardDebtDailyChart";
import { DashboardNetBalanceChart } from "@/components/dashboard/parts/DashboardNetBalanceChart";

interface DashboardChartsProps {
  members: MemberResponse[];
  cashOuts: CashOutResponse[];
  transfers: TransferResponse[];
}

export function DashboardCharts({
  members,
  cashOuts,
  transfers,
}: DashboardChartsProps) {
  const { t, locale } = useLocale();

  const othersLabel = t("dashboard.charts.others");

  const debtData = useMemo(
    () => buildPieData(members, othersLabel),
    [members, othersLabel],
  );

  const creditData = useMemo(
    () => buildCreditData(members, othersLabel),
    [members, othersLabel],
  );

  const columnData = useMemo(
    () => buildColumnData(cashOuts, transfers, locale),
    [cashOuts, transfers, locale],
  );

  const categoryData = useMemo(
    () =>
      buildCategoryData(cashOuts, (category) => {
        const key = `cashOut.category.${category}`;
        const label = t(key);
        return label === key ? category : label;
      }),
    [cashOuts, t],
  );

  return (
    // The copilot rail changes the content width independently of the
    // viewport, so the chart grid is queried on its own container.
    <div className="@container">
      <div className="animate-section grid gap-4 @[42rem]:grid-cols-2">
        <DashboardDonutCard
          title={t("dashboard.charts.debtByMember")}
          help={t("dashboard.charts.debtByMemberHelp")}
          emptyLabel={t("dashboard.charts.noDebt")}
          data={debtData}
        />
        <DashboardCreditChart
          title={t("dashboard.charts.creditByMember")}
          help={t("dashboard.charts.creditByMemberHelp")}
          emptyLabel={t("dashboard.charts.noCredit")}
          data={creditData}
        />
        <DashboardDebtDailyChart data={columnData} t={t} />
        <DashboardNetBalanceChart
          title={t("dashboard.charts.netBalance")}
          help={t("dashboard.charts.netBalanceHelp", { days: DAYS_WINDOW })}
          seriesLabel={t("dashboard.charts.netBalanceSeries")}
          emptyLabel={t("dashboard.charts.noActivity")}
          data={columnData}
        />
        <div className="@[42rem]:col-span-2">
          <DashboardCategoryBar
            title={t("dashboard.charts.spendByCategory")}
            help={t("dashboard.charts.spendByCategoryHelp", { days: DAYS_WINDOW })}
            emptyLabel={t("dashboard.charts.noCategory")}
            totalLabel={t("dashboard.charts.spendTotal")}
            data={categoryData}
          />
        </div>
      </div>
    </div>
  );
}
