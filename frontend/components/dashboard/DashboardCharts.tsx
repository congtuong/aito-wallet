"use client";

import { useMemo } from "react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useLocale } from "@/components/members/context/locale-context";
import {
  buildColumnData,
  buildPieData,
} from "@/components/dashboard/parts/dashboard-chart-data";
import { DashboardDebtByMemberChart } from "@/components/dashboard/parts/DashboardDebtByMemberChart";
import { DashboardDebtDailyChart } from "@/components/dashboard/parts/DashboardDebtDailyChart";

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

  const pieData = useMemo(() => {
    return buildPieData(members);
  }, [members]);

  const columnData = useMemo(() => {
    return buildColumnData(cashOuts, transfers, locale);
  }, [cashOuts, transfers, locale]);

  return (
    <div className="animate-section grid gap-4 lg:grid-cols-2">
      <DashboardDebtByMemberChart data={pieData} t={t} />
      <DashboardDebtDailyChart data={columnData} t={t} />
    </div>
  );
}
