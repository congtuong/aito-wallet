import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";

export const PIE_COLORS = [
  "#059669",
  "#0ea5e9",
  "#f59e0b",
  "#ef4444",
  "#8b5cf6",
  "#ec4899",
  "#14b8a6",
  "#f97316",
];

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
}

export function buildPieData(members: MemberResponse[]): PieDatum[] {
  return members
    .filter((m) => (m.remaining_debt ?? 0) > 0)
    .map((m) => ({
      name: m.name,
      value: m.remaining_debt ?? 0,
    }))
    .sort((a, b) => b.value - a.value);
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
      key: d.toISOString().slice(0, 10),
      label: d.toLocaleDateString(intlLocale, { day: "2-digit", month: "2-digit" }),
      date: d,
      owed: 0,
      settled: 0,
      net: 0,
    });
  }

  const byKey = new Map(days.map((d) => [d.key, d]));

  for (const co of cashOuts) {
    if (co.status === "cancelled") continue;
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
    if (bucket && tr.status === "completed") {
      bucket.settled += tr.amount;
    }
  }

  let running = 0;
  for (const d of days) {
    d.net = d.owed - d.settled;
    running += d.net;
  }

  return days;
}
