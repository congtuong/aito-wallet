"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import {
  PIE_LEGEND_ROWS,
  type PieDatum,
} from "@/components/dashboard/parts/dashboard-chart-data";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";
import { useChartTheme } from "@/lib/ui/use-chart-theme";

interface DashboardDonutCardProps {
  title: string;
  help: string;
  emptyLabel: string;
  data: PieDatum[];
}

/**
 * A donut with a value legend — the dashboard's shape for "who makes up this
 * total". The card widths here depend on the copilot rail, not the viewport,
 * so the legend wraps under the ring instead of being clipped beside it.
 */
export function DashboardDonutCard({
  title,
  help,
  emptyLabel,
  data,
}: DashboardDonutCardProps) {
  const palette = useChartPalette();
  const chart = useChartTheme();
  const hasData = data.length > 0;

  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-foreground">
          {title}
        </CardTitle>
        <p className="text-xs text-muted-foreground">{help}</p>
      </CardHeader>
      <CardContent className="pt-0">
        {hasData ? (
          <div className="flex flex-wrap items-center gap-3">
            <div className="mx-auto w-[160px] shrink-0">
              <ResponsiveContainer width="100%" height={180}>
                <PieChart>
                  <Pie
                    data={data}
                    cx="50%"
                    cy="50%"
                    innerRadius={44}
                    outerRadius={72}
                    paddingAngle={2}
                    isAnimationActive={false}
                    dataKey="value"
                    nameKey="name"
                    stroke={chart.card}
                    strokeWidth={2}
                  >
                    {data.map((d, idx) => (
                      <Cell key={d.name} fill={palette[idx % palette.length]} />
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
            </div>
            <ul className="min-w-[9rem] flex-1 space-y-1.5 text-xs">
              {data.slice(0, PIE_LEGEND_ROWS).map((d, idx) => (
                <li key={d.name} className="flex items-center justify-between gap-2">
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: palette[idx % palette.length] }}
                    />
                    <span className="truncate text-foreground">{d.name}</span>
                  </span>
                  <span className="shrink-0 tabular-nums text-muted-foreground">
                    {formatVnd(d.value)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="py-10 text-center text-sm text-muted-foreground">
            {emptyLabel}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
