"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { DAYS_WINDOW, type DailyDatum } from "@/components/dashboard/parts/dashboard-chart-data";
import { CHART_CHROME, chartTooltipStyles } from "@/lib/ui/chart-tokens";

interface DashboardDebtDailyChartProps {
  data: DailyDatum[];
  t: (key: string, vars?: Record<string, string | number>) => string;
}

export function DashboardDebtDailyChart({
  data,
  t
}: DashboardDebtDailyChartProps) {
  const hasColumn = data.some((d) => d.owed > 0 || d.settled > 0);
  // `var(--token)` resolves inside SVG presentation attributes (Chrome,
  // WebKit) and re-resolves on a theme flip, so no render-time snapshot is
  // needed here.
  const owedColor = CHART_CHROME.negative;
  const settledColor = CHART_CHROME.positive;

  return (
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
              data={data}
              margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
            >
              <CartesianGrid
                stroke={CHART_CHROME.grid}
                strokeOpacity={0.6}
                vertical={false}
              />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: CHART_CHROME.axis }}
                axisLine={{ stroke: CHART_CHROME.grid }}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                tick={{ fontSize: 10, fill: CHART_CHROME.axis }}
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
                cursor={{ fill: CHART_CHROME.cursor, fillOpacity: 0.35 }}
                {...chartTooltipStyles()}
                formatter={(value, name) => [
                  formatVnd(Number(value) || 0),
                  String(name),
                ]}
              />
              <Bar
                dataKey="owed"
                name={t("dashboard.charts.owed")}
                fill={owedColor}
                radius={[2, 2, 0, 0]}
                maxBarSize={10}
              />
              <Bar
                dataKey="settled"
                name={t("dashboard.charts.settled")}
                fill={settledColor}
                radius={[2, 2, 0, 0]}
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
  );
}
