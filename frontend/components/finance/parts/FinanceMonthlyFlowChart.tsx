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
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { CHART_CHROME, chartTooltipStyles } from "@/lib/ui/chart-tokens";
import type { MonthlyFlowDatum } from "./finance-overview-data";

interface FinanceMonthlyFlowChartProps {
  title: string;
  help: string;
  collectedLabel: string;
  spendLabel: string;
  emptyLabel: string;
  data: MonthlyFlowDatum[];
}

const COLLECTED_COLOR = "var(--chart-1)";
const SPEND_COLOR = CHART_CHROME.negative;

/**
 * Money in vs money out per month, from the server's aggregate buckets.
 *
 * A line would imply a continuous balance; these are discrete monthly flows,
 * so bars keep every month readable even when one dwarfs the others.
 */
export function FinanceMonthlyFlowChart({
  title,
  help,
  collectedLabel,
  spendLabel,
  emptyLabel,
  data,
}: FinanceMonthlyFlowChartProps) {
  const hasData = data.some((d) => d.collected > 0 || d.spend > 0);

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
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: COLLECTED_COLOR }}
                />
                {collectedLabel}
              </span>
              <span className="flex items-center gap-1.5">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: SPEND_COLOR }}
                />
                {spendLabel}
              </span>
            </div>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart
                data={data}
                margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
                barGap={4}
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
                  interval={0}
                />
                <YAxis
                  tick={{ fontSize: 10, fill: CHART_CHROME.axis }}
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
                  cursor={{ fill: CHART_CHROME.cursor, fillOpacity: 0.35 }}
                  {...chartTooltipStyles()}
                  formatter={(value, name) => [
                    formatVnd(Number(value) || 0),
                    String(name),
                  ]}
                />
                <Bar
                  dataKey="collected"
                  name={collectedLabel}
                  fill={COLLECTED_COLOR}
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  dataKey="spend"
                  name={spendLabel}
                  fill={SPEND_COLOR}
                  radius={[4, 4, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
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
