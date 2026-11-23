"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api/format";
import { resolveTokenColor } from "@/lib/ui/resolve-token-color";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";

import { formatMonthLabel, type MonthlyBalanceDatum } from "./member-overview";

interface MemberOpenBalanceChartProps {
  data: MonthlyBalanceDatum[];
}

/**
 * Open balance at each month end, both directions. A flat line means the
 * debt is not moving; a rising line means new debt outpaces settlements —
 * which the monthly flow bars alone cannot show.
 */
export function MemberOpenBalanceChart({ data }: MemberOpenBalanceChartProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const rows = data.map((d) => ({
    ...d,
    label: formatMonthLabel(d.key, intlLocale),
  }));
  const hasBalance = rows.some((d) => d.owe > 0 || d.receive > 0);
  const oweColor = resolveTokenColor("--destructive") ?? "#e7000b";
  const receiveColor = resolveTokenColor("--signal-success") ?? "#21bb6f";

  return (
    <Card className="rounded-xl border-border bg-card" data-testid="member-balance-chart">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium">
          {t("members.detail.chart.openBalance")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {t("members.detail.chart.openBalanceHelp")}
        </p>
      </CardHeader>
      <CardContent className="pt-0">
        {hasBalance ? (
          <ResponsiveContainer width="100%" height={220}>
            <LineChart
              data={rows}
              margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
            >
              <CartesianGrid stroke="hsl(var(--border))" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                axisLine={{ stroke: "hsl(var(--border))" }}
                tickLine={false}
              />
              <YAxis
                tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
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
                  backgroundColor: "hsl(var(--popover))",
                  border: "1px solid hsl(var(--border))",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: "hsl(var(--popover-foreground))" }}
                itemStyle={{ color: "hsl(var(--popover-foreground))" }}
                formatter={(value, name) => [
                  formatVnd(Number(value) || 0),
                  String(name),
                ]}
              />
              <Legend
                verticalAlign="bottom"
                iconType="circle"
                iconSize={8}
                wrapperStyle={{ fontSize: 11 }}
              />
              <Line
                type="monotone"
                dataKey="owe"
                name={t("members.detail.kpi.owe")}
                stroke={oweColor}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="receive"
                name={t("members.detail.kpi.receive")}
                stroke={receiveColor}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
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
