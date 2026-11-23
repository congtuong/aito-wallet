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

import {
  formatMonthLabel,
  OUTSTANDING_OLDER_KEY,
  type MonthlyBalanceDatum,
} from "./member-overview";

interface MemberOpenBalanceChartProps {
  data: MonthlyBalanceDatum[];
}

/**
 * Today's outstanding debt grouped by the month it was raised — an age
 * profile, not a historical balance. Rendered as horizontal bars because a
 * line would imply a continuous balance between months; a settled debt is
 * simply absent, and an open April debt stays in April.
 */
export function MemberOpenBalanceChart({ data }: MemberOpenBalanceChartProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const chart = useChartTheme();

  const rows = data.map((d) => ({
    ...d,
    label:
      d.key === OUTSTANDING_OLDER_KEY
        ? t("members.detail.chart.older")
        : formatMonthLabel(d.key, intlLocale),
  }));
  const hasBalance = rows.some((d) => d.owe > 0 || d.receive > 0);
  const oweColor = resolveTokenColor("--destructive") ?? "#e7000b";
  const receiveColor = resolveTokenColor("--signal-success") ?? "#21bb6f";
  const height = Math.max(160, rows.length * 32 + 40);

  return (
    <Card className="rounded-xl border-border bg-card" data-testid="member-age-chart">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium">
          {t("members.detail.chart.outstandingAge")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {t("members.detail.chart.outstandingAgeHelp")}
        </p>
      </CardHeader>
      <CardContent className="pt-0">
        {hasBalance ? (
          <ResponsiveContainer width="100%" height={height}>
            <BarChart
              data={rows}
              layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 0 }}
            >
              <CartesianGrid
                stroke={chart.grid}
                strokeOpacity={0.6}
                horizontal={false}
              />
              <XAxis
                type="number"
                hide
                domain={[0, "dataMax"]}
              />
              <YAxis
                type="category"
                dataKey="label"
                width={64}
                tick={{ fontSize: 11, fill: chart.axis }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: chart.cursor, fillOpacity: 0.6 }}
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
              <Legend
                verticalAlign="bottom"
                wrapperStyle={{ fontSize: 11 }}
                content={() => (
                  <ul className="flex flex-wrap items-center justify-center gap-3 pt-1 text-[11px] text-muted-foreground">
                    <li className="flex items-center gap-1.5">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: oweColor }}
                      />
                      {t("members.detail.kpi.owe")}
                    </li>
                    <li className="flex items-center gap-1.5">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: receiveColor }}
                      />
                      {t("members.detail.kpi.receive")}
                    </li>
                  </ul>
                )}
              />
              <Bar
                dataKey="owe"
                name={t("members.detail.kpi.owe")}
                fill={oweColor}
                radius={[0, 4, 4, 0]}
                maxBarSize={12}
              />
              <Bar
                dataKey="receive"
                name={t("members.detail.kpi.receive")}
                fill={receiveColor}
                radius={[0, 4, 4, 0]}
                maxBarSize={12}
              />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p className="py-10 text-center text-sm text-muted-foreground">
            {t("members.detail.chart.outstandingAgeEmpty")}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
