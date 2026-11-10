"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import type { CategoryDatum } from "@/components/dashboard/parts/dashboard-chart-data";
import { useChartPalette } from "@/components/dashboard/parts/use-chart-palette";

interface DashboardCategoryBarProps {
  title: string;
  help: string;
  emptyLabel: string;
  totalLabel: string;
  data: CategoryDatum[];
}

/** Neutral steps for every category past the largest one. */
const NEUTRAL_STEPS = [0.55, 0.4, 0.28, 0.18, 0.12];

/**
 * Parts of a whole as one stacked proportion bar: the largest category takes
 * the accent, the rest step down in neutral, and the legend carries the
 * numbers. A donut would spend eight hues to say what one bar says at a
 * glance.
 */
export function DashboardCategoryBar({
  title,
  help,
  emptyLabel,
  totalLabel,
  data,
}: DashboardCategoryBarProps) {
  const palette = useChartPalette();
  const accent = palette[0] ?? "#21bb6f";
  const neutral = palette[3] ?? "#6b727e";
  const total = data.reduce((sum, d) => sum + d.value, 0);

  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-foreground">
          {title}
        </CardTitle>
        <p className="text-xs text-muted-foreground">{help}</p>
      </CardHeader>
      <CardContent className="pt-0">
        {total > 0 ? (
          <div className="space-y-4">
            <div>
              <p className="text-xs text-muted-foreground">{totalLabel}</p>
              <p className="text-xl font-semibold tabular-nums text-foreground">
                {formatVnd(total)}
              </p>
            </div>

            <div
              className="flex h-3 w-full overflow-hidden rounded-sm bg-muted"
              role="img"
              aria-label={data
                .map((d) => `${d.name}: ${formatVnd(d.value)}`)
                .join(", ")}
            >
              {data.map((d, idx) => (
                <div
                  key={d.name}
                  style={{
                    width: `${(d.value / total) * 100}%`,
                    backgroundColor: idx === 0 ? accent : neutral,
                    opacity: idx === 0 ? 1 : NEUTRAL_STEPS[idx - 1] ?? 0.1,
                  }}
                />
              ))}
            </div>

            <ul className="grid gap-1.5 text-xs sm:grid-cols-2">
              {data.map((d, idx) => (
                <li
                  key={d.name}
                  className="flex items-center justify-between gap-2"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded-full"
                      style={{
                        backgroundColor: idx === 0 ? accent : neutral,
                        opacity: idx === 0 ? 1 : NEUTRAL_STEPS[idx - 1] ?? 0.1,
                      }}
                    />
                    <span className="truncate text-foreground">{d.name}</span>
                  </span>
                  <span className="shrink-0 tabular-nums text-muted-foreground">
                    {formatVnd(d.value)}
                    <span className="ml-2 text-muted-foreground/70">
                      {Math.round((d.value / total) * 100)}%
                    </span>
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
