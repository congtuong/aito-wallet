"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";
import { formatVnd } from "@/lib/api";

export interface PortalChartDatum {
  name: string;
  value: number;
}

export function PortalDonutCard({
  title,
  help,
  emptyLabel,
  data,
  colorIndices,
}: {
  title: string;
  help: string;
  emptyLabel: string;
  data: PortalChartDatum[];
  colorIndices?: number[];
}) {
  const palette = useChartPalette();
  const hasData = data.length > 0;

  const colorFor = (index: number) => {
    const mapped = colorIndices?.[index];
    return palette[(mapped ?? index) % palette.length];
  };

  return (
    <Card className="duo-glass h-full rounded-[var(--duo-radius)]">
      <CardHeader className="px-4 pb-2 pt-4">
        <CardTitle className="text-sm font-medium text-foreground">
          {title}
        </CardTitle>
        <p className="text-xs text-muted-foreground">{help}</p>
      </CardHeader>
      <CardContent className="px-4 pb-4 pt-0">
        {hasData ? (
          <div className="flex flex-col items-center gap-3">
            <div className="mx-auto w-[150px] shrink-0">
              <ResponsiveContainer width="100%" height={170}>
                <PieChart>
                  <Pie
                    data={data}
                    cx="50%"
                    cy="50%"
                    innerRadius={42}
                    outerRadius={68}
                    paddingAngle={2}
                    isAnimationActive={false}
                    dataKey="value"
                    nameKey="name"
                    stroke="hsl(var(--card))"
                    strokeWidth={2}
                  >
                    {data.map((datum, index) => (
                      <Cell key={datum.name} fill={colorFor(index)} />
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
            </div>
            <ul className="w-full min-w-[8rem] space-y-1.5 text-xs">
              {data.map((datum, index) => (
                <li
                  key={datum.name}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{ backgroundColor: colorFor(index) }}
                    />
                    <span className="truncate text-foreground">
                      {datum.name}
                    </span>
                  </span>
                  <span className="shrink-0 tabular-nums text-muted-foreground">
                    {formatVnd(datum.value)}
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
