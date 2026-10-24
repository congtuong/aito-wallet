"use client";

import {
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { PIE_COLORS, type PieDatum } from "@/components/dashboard/parts/dashboard-chart-data";

interface DashboardDebtByMemberChartProps {
  data: PieDatum[];
  t: (key: string) => string;
}

export function DashboardDebtByMemberChart({
  data,
  t
}: DashboardDebtByMemberChartProps) {
  const hasPie = data.length > 0;

  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-foreground">
          {t("dashboard.charts.debtByMember")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {t("dashboard.charts.debtByMemberHelp")}
        </p>
      </CardHeader>
      <CardContent className="pt-0">
        {hasPie ? (
          <div className="grid grid-cols-1 sm:grid-cols-[180px_1fr] gap-3 items-center">
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie
                  data={data}
                  cx="50%"
                  cy="50%"
                  innerRadius={48}
                  outerRadius={80}
                  paddingAngle={2}
                  dataKey="value"
                  nameKey="name"
                  stroke="hsl(var(--card))"
                  strokeWidth={2}
                >
                  {data.map((_, idx) => (
                    <Cell
                      key={idx}
                      fill={PIE_COLORS[idx % PIE_COLORS.length]}
                    />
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
            <ul className="space-y-1.5 text-xs">
              {data.slice(0, 6).map((d, idx) => (
                <li
                  key={d.name}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="flex items-center gap-2 min-w-0">
                    <span
                      className="h-2.5 w-2.5 rounded-full shrink-0"
                      style={{
                        backgroundColor:
                          PIE_COLORS[idx % PIE_COLORS.length],
                      }}
                    />
                    <span className="truncate text-foreground">
                      {d.name}
                    </span>
                  </span>
                  <span className="tabular-nums text-muted-foreground shrink-0">
                    {formatVnd(d.value)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="py-10 text-center text-sm text-muted-foreground">
            {t("dashboard.charts.noDebt")}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
