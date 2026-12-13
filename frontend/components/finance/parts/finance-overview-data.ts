import type { MonthlyBreakdown } from "@/components/dashboard/types/report";

/** Months the finance overview chart shows before folding older history away. */
export const MONTHS_WINDOW = 6;

export interface MonthlyFlowDatum {
  /** `YYYY-MM`, stable React key. */
  key: string;
  label: string;
  /** Top-ups collected that month. */
  collected: number;
  /** Closed expenses that month. */
  spend: number;
}

function monthKey(date: Date): string {
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  return `${date.getFullYear()}-${month}`;
}

function parseMonth(value: string): Date | null {
  // The API sends `YYYY-MM-01`; parsing the parts avoids `Date("2026-05-01")`
  // being read as UTC midnight and shifting into the previous month west of
  // UTC.
  const match = /^(\d{4})-(\d{2})/.exec(value);
  if (!match) return null;
  return new Date(Number(match[1]), Number(match[2]) - 1, 1);
}

/**
 * Zero-fill the server's month buckets into a fixed window.
 *
 * The API omits months with no activity, so charting its rows directly would
 * draw a broken price line that skips quiet months. Every bucket in the
 * window is present here, in calendar order.
 */
export function buildMonthlyFlowData(
  rows: MonthlyBreakdown[],
  locale: string,
  window = MONTHS_WINDOW,
  now: Date = new Date(),
): MonthlyFlowDatum[] {
  const byKey = new Map<string, MonthlyBreakdown>();
  for (const row of rows) {
    const date = parseMonth(row.month);
    if (date) byKey.set(monthKey(date), row);
  }

  const months: MonthlyFlowDatum[] = [];
  for (let offset = window - 1; offset >= 0; offset--) {
    const date = new Date(now.getFullYear(), now.getMonth() - offset, 1);
    const key = monthKey(date);
    const row = byKey.get(key);
    months.push({
      key,
      label: date.toLocaleDateString(locale, {
        month: "short",
        year: "2-digit",
      }),
      collected: row?.total_payments ?? 0,
      spend: row?.total_cash_outs ?? 0,
    });
  }
  return months;
}
