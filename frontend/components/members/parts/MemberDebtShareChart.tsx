"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api/format";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";
import { useChartTheme } from "@/lib/ui/use-chart-theme";
import { useLocale } from "@/components/members/context/locale-context";

import type { DebtShare } from "./member-overview";

interface MemberDebtShareChartProps {
  share: DebtShare;
}

/**
 * How the open debt is distributed across counterparties. The ring answers
 * "who makes up this total" — the transfer list below answers "which charge".
 * Slice size is absolute exposure; the legend keeps the sign so a debt is
 * never confused with a receivable.
 */
export function MemberDebtShareChart({ share }: MemberDebtShareChartProps) {
  const { t } = useLocale();
  const palette = useChartPalette();
  const chart = useChartTheme();
  const { slices, total, direction } = share;
  const sideLabel =
    direction === "owe"
      ? t("members.detail.kpi.owe")
      : t("members.detail.kpi.receive");

  return (
    <Card
      className="h-full rounded-xl border-border bg-card"
      data-testid="member-debt-share"
    >
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium">
          {t("members.detail.chart.debtShare")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {direction === "owe"
            ? t("members.detail.chart.debtShareOwe")
            : t("members.detail.chart.debtShareReceive")}
        </p>
      </CardHeader>
      <CardContent className="pt-0">
        {slices.length === 0 ? (
          <p className="py-10 text-center text-sm text-muted-foreground">
            {t("members.detail.chart.empty")}
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative mx-auto w-[170px] shrink-0">
              <ResponsiveContainer width="100%" height={190}>
                <PieChart>
                  <Pie
                    data={slices}
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={78}
                    paddingAngle={2}
                    isAnimationActive={false}
                    dataKey="value"
                    nameKey="label"
                    stroke={chart.card}
                    strokeWidth={2}
                  >
                    {slices.map((slice, index) => (
                      <Cell
                        key={slice.key}
                        fill={palette[index % palette.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: chart.tooltipBackground,
                      border: `1px solid ${chart.tooltipBorder}`,
                      borderRadius: 8,
                      fontSize: 12,
                      color: chart.tooltipText,
                    }}
                    labelStyle={{ color: chart.tooltipText }}
                    itemStyle={{ color: chart.tooltipText }}
                    formatter={(value, name) => [
                      formatVnd(Number(value) || 0),
                      String(name),
                    ]}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span className="text-[10px] uppercase tracking-wide text-muted-foreground">
                  {sideLabel}
                </span>
                <span className="text-sm font-semibold tabular-nums">
                  {formatVnd(total)}
                </span>
              </div>
            </div>

            <ul className="min-w-[9rem] flex-1 space-y-1.5 text-xs">
              {slices.map((slice, index) => {
                const percent =
                  total > 0 ? Math.round((slice.value / total) * 100) : 0;
                return (
                  <li
                    key={slice.key}
                    className="flex items-center justify-between gap-2"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{
                          backgroundColor: palette[index % palette.length],
                        }}
                      />
                      <span className="truncate text-foreground">
                        {slice.label ||
                          t("members.detail.chart.others", {
                            count: share.othersCount,
                          })}
                      </span>
                      <span className="shrink-0 text-muted-foreground">
                        {percent}%
                      </span>
                    </span>
                    <span className="shrink-0 tabular-nums text-muted-foreground">
                      {slice.remaining < 0 ? "-" : "+"}
                      {formatVnd(slice.value)}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
