"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import type { DailyDatum } from "@/components/dashboard/parts/dashboard-chart-data";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";

interface DashboardNetBalanceChartProps {
  title: string;
  help: string;
  seriesLabel: string;
  emptyLabel: string;
  data: DailyDatum[];
}

/**
 * Cumulative owed-minus-settled across the window: the trend the daily bars
 * only show as noise. A rising line means the group is running up debt.
 */
export function DashboardNetBalanceChart({
  title,
  help,
  seriesLabel,
  emptyLabel,
  data,
}: DashboardNetBalanceChartProps) {
  const palette = useChartPalette();
  const stroke = palette[2] ?? "#0089ca";
  const hasData = data.some((d) => d.cumulative !== 0);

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
          <ResponsiveContainer width="100%" height={220}>
            <LineChart
              data={data}
              margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
            >
              <CartesianGrid
                stroke="hsl(var(--border))"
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
                tickFormatter={(value: number) =>
                  value >= 1_000_000
                    ? `${(value / 1_000_000).toFixed(1)}M`
                    : value >= 1_000
                      ? `${(value / 1_000).toFixed(0)}k`
                      : `${value}`
                }
              />
              <ReferenceLine y={0} stroke="hsl(var(--border))" />
              <Tooltip
                contentStyle={{
                  backgroundColor: "hsl(var(--popover))",
                  border: "1px solid hsl(var(--border))",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelStyle={{ color: "hsl(var(--popover-foreground))" }}
                itemStyle={{ color: "hsl(var(--popover-foreground))" }}
                formatter={(value) => [formatVnd(Number(value) || 0), seriesLabel]}
              />
              <Line
                type="monotone"
                dataKey="cumulative"
                name={seriesLabel}
                stroke={stroke}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="py-10 text-center text-sm text-muted-foreground">
            {emptyLabel}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
