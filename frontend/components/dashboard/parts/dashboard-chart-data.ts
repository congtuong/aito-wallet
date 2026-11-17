import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

/**
 * The palette the charts draw from, as CSS custom-property names.
 *
 * Recharts writes these straight into an SVG `fill` attribute, and an SVG
 * presentation attribute cannot resolve `var(--token)` — so the values are
 * read out of the cascade and flattened at render time by
 * `resolveTokenColors`. Naming the tokens here (rather than baking hex
 * literals) is what keeps the charts on the theme instead of on a
 * hard-coded rainbow.
 *
 * Every token here is a distinct hue: chart-1..8 are the eight series the
 * theme defines. Never point a slice at `--primary`/`--signal-*` — those
 * alias the same hue as chart-1/chart-3 and would paint two slices the
 * same colour.
 */
export const PIE_COLOR_TOKENS = [
  "--chart-1",
  "--chart-2",
  "--chart-3",
  "--chart-4",
  "--chart-5",
  "--chart-6",
  "--chart-7",
  "--chart-8",
];

/**
 * Slices a donut can paint before it has to reuse a colour. Rows past this
 * are folded into a trailing "others" slice, so two members never share a
 * colour.
 */
export const MAX_PIE_SLICES = PIE_COLOR_TOKENS.length;

/** Legend rows shown next to a donut — one per slice, so no colour is
 *  explained only by a tooltip. */
export const PIE_LEGEND_ROWS = MAX_PIE_SLICES;

export const DAYS_WINDOW = 30;

export interface PieDatum {
  name: string;
  value: number;
}

export interface DailyDatum {
  key: string;
  label: string;
  date: Date;
  owed: number;
  settled: number;
  net: number;
  /** Running sum of `net` since the start of the window. */
  cumulative: number;
}

export interface CategoryDatum {
  name: string;
  value: number;
}

/** Collapse everything past `MAX_PIE_SLICES` into a single "others" row. */
function foldTail(data: PieDatum[], othersLabel: string): PieDatum[] {
  if (data.length <= MAX_PIE_SLICES) return data;
  const head = data.slice(0, MAX_PIE_SLICES - 1);
  const tailTotal = data
    .slice(MAX_PIE_SLICES - 1)
    .reduce((sum, d) => sum + d.value, 0);
  return [...head, { name: othersLabel, value: tailTotal }];
}

/** `YYYY-MM-DD` in the viewer's timezone. */
function localDateKey(date: Date): string {
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function buildPieData(
  members: MemberResponse[],
  othersLabel = "Others",
): PieDatum[] {
  const rows = members
    .filter((m) => (m.remaining_debt ?? 0) > 0)
    .map((m) => ({
      name: m.name,
      value: m.remaining_debt ?? 0,
    }))
    .sort((a, b) => b.value - a.value);
  return foldTail(rows, othersLabel);
}

/** Members holding credit — the other half of the balance sheet. */
export function buildCreditData(
  members: MemberResponse[],
  othersLabel = "Others",
): PieDatum[] {
  const rows = members
    .filter((m) => (m.credit ?? 0) > 0)
    .map((m) => ({
      name: m.name,
      value: m.credit ?? 0,
    }))
    .sort((a, b) => b.value - a.value);
  return foldTail(rows, othersLabel);
}

/** Spend per cash-out category inside the chart window, largest first. */
export function buildCategoryData(
  cashOuts: CashOutResponse[],
  translateCategory: (category: string) => string,
  windowDays = DAYS_WINDOW,
): CategoryDatum[] {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const start = new Date(today);
  start.setDate(today.getDate() - (windowDays - 1));
  const startKey = localDateKey(start);

  const totals = new Map<string, CategoryDatum>();
  for (const cashOut of cashOuts) {
    if (cashOut.status === "cancelled") continue;
    // Pending expenses have not created debt yet; only approved/closed rows
    // belong in spend totals. Legacy `open` rows keep their old behaviour.
    if (cashOut.status === "pending_approval") continue;
    if (cashOut.created_at.slice(0, 10) < startKey) continue;
    const category = cashOut.category ?? "other";
    const row = totals.get(category) ?? {
      name: translateCategory(category),
      value: 0,
    };
    row.value += cashOut.total_amount;
    totals.set(category, row);
  }

  return [...totals.values()].sort((a, b) => b.value - a.value);
}

export function buildColumnData(
  cashOuts: CashOutResponse[],
  transfers: TransferResponse[],
  locale: string
): DailyDatum[] {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const days: DailyDatum[] = [];
  const intlLocale = locale === "vi" ? "vi-VN" : "en-US";
  for (let i = DAYS_WINDOW - 1; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    days.push({
      // Local calendar day. `toISOString()` would shift the key a day back
      // for every timezone east of UTC, so today's cash-outs landed in a
      // bucket that did not exist.
      key: localDateKey(d),
      label: d.toLocaleDateString(intlLocale, { day: "2-digit", month: "2-digit" }),
      date: d,
      owed: 0,
      settled: 0,
      net: 0,
      cumulative: 0,
    });
  }

  const byKey = new Map(days.map((d) => [d.key, d]));

  for (const co of cashOuts) {
    if (co.status === "cancelled") continue;
    if (co.status === "pending_approval") continue;
    const key = co.created_at.slice(0, 10);
    const bucket = byKey.get(key);
    if (bucket) {
      bucket.owed += co.total_amount;
    }
  }

  for (const tr of transfers) {
    if (tr.status === "cancelled") continue;
    const withFallback = tr as { updated_at?: string };
    const ref = tr.created_at || withFallback.updated_at;
    if (!ref) continue;
    const key = ref.slice(0, 10);
    const bucket = byKey.get(key);
    if (!bucket) continue;
    // A partial settlement has moved real money even while the transfer
    // remains open. Counting only `completed` rows made the daily debt line
    // keep showing the full obligation after a partial payment.
    if (tr.status === "completed") {
      bucket.settled += tr.amount;
    } else if (tr.status === "partially_paid") {
      bucket.settled += tr.paid_amount ?? 0;
    }
  }

  let running = 0;
  for (const d of days) {
    d.net = d.owed - d.settled;
    running += d.net;
    d.cumulative = running;
  }

  return days;
}
