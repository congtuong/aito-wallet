"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import type { PieDatum } from "@/components/dashboard/parts/dashboard-chart-data";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";

interface DashboardCreditChartProps {
  title: string;
  help: string;
  emptyLabel: string;
  data: PieDatum[];
}

/**
 * Who the group currently owes money to — the mirror of the debt donut.
 *
 * Bars rather than a second donut: the question is "who is owed the most",
 * an ordered comparison, and a bar list answers it at any card width without
 * a tooltip. One accent for every row; the ranking is the order.
 */
export function DashboardCreditChart({
  title,
  help,
  emptyLabel,
  data,
}: DashboardCreditChartProps) {
  const palette = useChartPalette();
  const accent = palette[0] ?? "#21bb6f";
  const max = data.reduce((peak, d) => Math.max(peak, d.value), 0);

  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-foreground">
          {title}
        </CardTitle>
        <p className="text-xs text-muted-foreground">{help}</p>
      </CardHeader>
      <CardContent className="pt-0">
        {max > 0 ? (
          <ul className="space-y-2.5">
            {data.map((d) => (
              <li key={d.name} className="space-y-1">
                <div className="flex items-baseline justify-between gap-2 text-xs">
                  <span className="min-w-0 truncate text-foreground">
                    {d.name}
                  </span>
                  <span className="shrink-0 tabular-nums text-muted-foreground">
                    {formatVnd(d.value)}
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-sm bg-muted">
                  <div
                    className="h-2 rounded-r-sm"
                    style={{
                      width: `${(d.value / max) * 100}%`,
                      backgroundColor: accent,
                    }}
                  />
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="py-10 text-center text-sm text-muted-foreground">
            {emptyLabel}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
