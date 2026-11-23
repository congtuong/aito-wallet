"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api/format";
import { resolveTokenColor } from "@/lib/ui/resolve-token-color";
import { useChartTheme } from "@/lib/ui/use-chart-theme";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";

import { formatMonthLabel, type MonthlyFlowDatum } from "./member-overview";

interface MemberCashflowChartProps {
  data: MonthlyFlowDatum[];
}

/**
 * Monthly cash flow for one member: debt taken on versus debt settled. The
 * transfer list answers "what is still open"; only this answers when it was
 * incurred and when it was paid off.
 */
export function MemberCashflowChart({ data }: MemberCashflowChartProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const chart = useChartTheme();
  const rows = data.map((d) => ({
    ...d,
    label: formatMonthLabel(d.key, intlLocale),
  }));
  const hasFlow = rows.some((d) => d.incurred > 0 || d.paid > 0);
  // Recharts writes straight into an SVG `fill`, which cannot resolve
  // `var(--token)`; flatten the theme tokens first.
  const incurredColor = resolveTokenColor("--destructive") ?? "#e7000b";
  const paidColor = resolveTokenColor("--signal-success") ?? "#21bb6f";

  return (
    <Card
      className="h-full rounded-xl border-border bg-card"
      data-testid="member-cashflow-chart"
    >
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium">
          {t("members.detail.chart.cashflow")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {t("members.detail.chart.cashflowHelp")}
        </p>
      </CardHeader>
      <CardContent className="pt-0">
        {hasFlow ? (
          <ResponsiveContainer width="100%" height={220}>
            <BarChart
              data={rows}
              margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
            >
              <CartesianGrid
                stroke={chart.grid}
                strokeOpacity={0.6}
                vertical={false}
              />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: chart.axis }}
                axisLine={{ stroke: chart.grid }}
                tickLine={false}
              />
              <YAxis
                tick={{ fontSize: 10, fill: chart.axis }}
                axisLine={false}
                tickLine={false}
                tickFormatter={(value: number) =>
                  value >= 1_000_000
                    ? `${(value / 1_000_000).toFixed(1)}M`
                    : value >= 1_000
                      ? `${Math.round(value / 1_000)}k`
                      : `${value}`
                }
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: chart.tooltipBackground,
                  border: `1px solid ${chart.tooltipBorder}`,
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: chart.tooltipText }}
                itemStyle={{ color: chart.tooltipText }}
                formatter={(value, name) => [
                  formatVnd(Number(value) || 0),
                  String(name),
                ]}
              />
              <Bar
                dataKey="incurred"
                name={t("members.detail.chart.incurred")}
                fill={incurredColor}
                radius={[2, 2, 0, 0]}
                maxBarSize={14}
              />
              <Bar
                dataKey="paid"
                name={t("members.detail.chart.paid")}
                fill={paidColor}
                radius={[2, 2, 0, 0]}
                maxBarSize={14}
              />
              <Legend
                verticalAlign="bottom"
                wrapperStyle={{ fontSize: 11 }}
                content={() => (
                  <ul className="flex flex-wrap items-center justify-center gap-3 pt-1 text-[11px] text-muted-foreground">
                    <li className="flex items-center gap-1.5">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: incurredColor }}
                      />
                      {t("members.detail.chart.incurred")}
                    </li>
                    <li className="flex items-center gap-1.5">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: paidColor }}
                      />
                      {t("members.detail.chart.paid")}
                    </li>
                  </ul>
                )}
              />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p className="py-10 text-center text-sm text-muted-foreground">
            {t("members.detail.chart.empty")}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
