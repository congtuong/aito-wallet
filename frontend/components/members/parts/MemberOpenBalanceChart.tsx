"use client";

import { useId } from "react";
import {
  Area,
  AreaChart,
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
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";

import { formatMonthLabel, type MonthlyBalanceDatum } from "./member-overview";

interface MemberOpenBalanceChartProps {
  data: MonthlyBalanceDatum[];
}

/**
 * Open balance at each month end, both directions, drawn as a filled trend so
 * the shape reads before the numbers: a flat line means the debt is not
 * moving, a rising one means new debt outpaces settlements.
 */
export function MemberOpenBalanceChart({ data }: MemberOpenBalanceChartProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const id = useId().replace(/:/g, "");
  const oweGradient = `member-owe-${id}`;
  const receiveGradient = `member-receive-${id}`;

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
          <ResponsiveContainer width="100%" height={230}>
            <AreaChart
              data={rows}
              margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
            >
              <defs>
                <linearGradient id={oweGradient} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={oweColor} stopOpacity={0.28} />
                  <stop offset="100%" stopColor={oweColor} stopOpacity={0.02} />
                </linearGradient>
                <linearGradient
                  id={receiveGradient}
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="0%"
                    stopColor={receiveColor}
                    stopOpacity={0.28}
                  />
                  <stop
                    offset="100%"
                    stopColor={receiveColor}
                    stopOpacity={0.02}
                  />
                </linearGradient>
              </defs>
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
              <Area
                type="monotone"
                dataKey="owe"
                name={t("members.detail.kpi.owe")}
                stroke={oweColor}
                strokeWidth={2}
                fill={`url(#${oweGradient})`}
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
              />
              <Area
                type="monotone"
                dataKey="receive"
                name={t("members.detail.kpi.receive")}
                stroke={receiveColor}
                strokeWidth={2}
                fill={`url(#${receiveGradient})`}
                dot={false}
                activeDot={{ r: 3 }}
                isAnimationActive={false}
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
            </AreaChart>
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
