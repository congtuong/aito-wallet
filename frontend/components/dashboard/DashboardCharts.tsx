"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  CashOutResponse,
  MemberResponse,
  TransferResponse,
} from "@/lib/types";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

interface DashboardChartsProps {
  members: MemberResponse[];
  cashOuts: CashOutResponse[];
  transfers: TransferResponse[];
}

const PIE_COLORS = [
  "#059669",
  "#0ea5e9",
  "#f59e0b",
  "#ef4444",
  "#8b5cf6",
  "#ec4899",
  "#14b8a6",
  "#f97316",
];

const DAYS_WINDOW = 30;

export function DashboardCharts({
  members,
  cashOuts,
  transfers,
}: DashboardChartsProps) {
  const { t, locale } = useLocale();

  const pieData = useMemo(() => {
    return members
      .filter((m) => (m.remaining_debt ?? 0) > 0)
      .map((m) => ({
        name: m.name,
        value: m.remaining_debt ?? 0,
      }))
      .sort((a, b) => b.value - a.value);
  }, [members]);

  const columnData = useMemo(() => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const days: { label: string; key: string; date: Date; owed: number; settled: number; net: number }[] = [];
    const intlLocale = locale === "vi" ? "vi-VN" : "en-US";
    for (let i = DAYS_WINDOW - 1; i >= 0; i--) {
      const d = new Date(today);
      d.setDate(today.getDate() - i);
      days.push({
        key: d.toISOString().slice(0, 10),
        label: d.toLocaleDateString(intlLocale, { day: "2-digit", month: "2-digit" }),
        date: d,
        owed: 0,
        settled: 0,
        net: 0,
      });
    }

    const byKey = new Map(days.map((d) => [d.key, d]));

    for (const co of cashOuts) {
      if (co.status === "cancelled") continue;
      const key = co.created_at.slice(0, 10);
      const bucket = byKey.get(key);
      if (bucket) {
        bucket.owed += co.total_amount;
      }
    }

    for (const tr of transfers) {
      if (tr.status === "cancelled") continue;
      const ref = tr.created_at || (tr as { updated_at?: string }).updated_at;
      if (!ref) continue;
      const key = ref.slice(0, 10);
      const bucket = byKey.get(key);
      if (bucket && tr.status === "completed") {
        bucket.settled += tr.amount;
      }
    }

    let running = 0;
    for (const d of days) {
      d.net = d.owed - d.settled;
      running += d.net;
    }

    return days;
  }, [cashOuts, transfers, locale]);

  const hasPie = pieData.length > 0;
  const hasColumn = columnData.some((d) => d.owed > 0 || d.settled > 0);

  return (
    <div className="animate-section grid gap-4 lg:grid-cols-2">
      <Card className="rounded-xl border border-border bg-card">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-foreground">
            {t("dashboard.charts.debtByMember")}
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            {t("dashboard.charts.debtByMemberHelp")}
          </p>
        </CardHeader>
        <CardContent className="pt-0">
          {hasPie ? (
            <div className="grid grid-cols-1 sm:grid-cols-[180px_1fr] gap-3 items-center">
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={80}
                    paddingAngle={2}
                    dataKey="value"
                    nameKey="name"
                    stroke="hsl(var(--card))"
                    strokeWidth={2}
                  >
                    {pieData.map((_, idx) => (
                      <Cell
                        key={idx}
                        fill={PIE_COLORS[idx % PIE_COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--popover))",
                      border: "1px solid hsl(var(--border))",
                      borderRadius: 8,
                      fontSize: 12,
                      color: "hsl(var(--popover-foreground))",
                    }}
                    labelStyle={{ color: "hsl(var(--popover-foreground))" }}
                    itemStyle={{ color: "hsl(var(--popover-foreground))" }}
                    formatter={(value, name) => [
                      formatVnd(Number(value) || 0),
                      String(name),
                    ]}
                  />
                </PieChart>
              </ResponsiveContainer>
              <ul className="space-y-1.5 text-xs">
                {pieData.slice(0, 6).map((d, idx) => (
                  <li
                    key={d.name}
                    className="flex items-center justify-between gap-2"
                  >
                    <span className="flex items-center gap-2 min-w-0">
                      <span
                        className="h-2.5 w-2.5 rounded-full shrink-0"
                        style={{
                          backgroundColor:
                            PIE_COLORS[idx % PIE_COLORS.length],
                        }}
                      />
                      <span className="truncate text-foreground">
                        {d.name}
                      </span>
                    </span>
                    <span className="tabular-nums text-muted-foreground shrink-0">
                      {formatVnd(d.value)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <div className="py-10 text-center text-sm text-muted-foreground">
              {t("dashboard.charts.noDebt")}
            </div>
          )}
        </CardContent>
      </Card>

      <Card className="rounded-xl border border-border bg-card">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-foreground">
            {t("dashboard.charts.debtDaily")}
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            {t("dashboard.charts.debtDailyHelp", { days: DAYS_WINDOW })}
          </p>
        </CardHeader>
        <CardContent className="pt-0">
          {hasColumn ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart
                data={columnData}
                margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
              >
                <CartesianGrid
                  stroke="hsl(var(--border))"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                  axisLine={{ stroke: "hsl(var(--border))" }}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: number) =>
                    v >= 1_000_000
                      ? `${(v / 1_000_000).toFixed(1)}M`
                      : v >= 1_000
                        ? `${(v / 1_000).toFixed(0)}k`
                        : `${v}`
                  }
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "hsl(var(--popover))",
                    border: "1px solid hsl(var(--border))",
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                  formatter={(value, name) => [
                    formatVnd(Number(value) || 0),
                    String(name),
                  ]}
                  labelStyle={{ color: "hsl(var(--popover-foreground))" }}
                  itemStyle={{ color: "hsl(var(--popover-foreground))" }}
                />
                <Bar
                  dataKey="owed"
                  name={t("dashboard.charts.owed")}
                  fill="#ef4444"
                  radius={[4, 4, 0, 0]}
                  maxBarSize={10}
                />
                <Bar
                  dataKey="settled"
                  name={t("dashboard.charts.settled")}
                  fill="#059669"
                  radius={[4, 4, 0, 0]}
                  maxBarSize={10}
                />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="py-10 text-center text-sm text-muted-foreground">
              {t("dashboard.charts.noActivity")}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
