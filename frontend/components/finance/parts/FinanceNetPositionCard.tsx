"use client";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { NumberTicker } from "@/components/motion/NumberTicker";
import type { Translate } from "./translate";

interface FinanceNetPositionCardProps {
  t: Translate;
  netPosition: number;
  remaining: number;
  credit: number;
}

export function FinanceNetPositionCard({
  t,
  netPosition,
  remaining,
  credit,
}: FinanceNetPositionCardProps) {
  // Net position = credit I can claim minus what I still owe. Positive means
  // the group owes me; negative means I owe the group.
  const netIsPositive = netPosition > 0;
  const netIsZero = netPosition === 0;

  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardContent className="p-4 md:p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
              {t("finance.summary.netPosition")}
            </p>
            <p
              className={`text-xl md:text-2xl font-semibold tracking-tight tabular-nums truncate ${
                netIsZero
                  ? "text-foreground"
                  : netIsPositive
                    ? "text-accent dark:text-accent"
                    : "text-destructive"
              }`}
            >
              {netIsZero ? (
                "—"
              ) : (
                <>
                  {netIsPositive ? "+" : "−"}
                  <NumberTicker
                    value={Math.abs(netPosition)}
                    format={formatVnd}
                  />
                </>
              )}
            </p>
            <p className="text-xs text-muted-foreground">
              {netIsZero
                ? t("finance.summary.allSettled")
                : netIsPositive
                  ? t("finance.summary.youAreOwed")
                  : t("finance.summary.youOwe")}
            </p>
          </div>
          <div
            className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${
              netIsZero
                ? "bg-muted text-muted-foreground"
                : netIsPositive
                  ? "bg-accent/10 text-accent"
                  : "bg-destructive/10 text-destructive"
            }`}
          >
            <ArrowDownRight
              className={`h-4 w-4 ${netIsPositive ? "" : "rotate-180"}`}
            />
          </div>
        </div>
        {!netIsZero && (
          <div className="mt-3 flex items-center gap-3 text-xs text-muted-foreground border-t border-border pt-3">
            <span className="flex items-center gap-1 text-destructive">
              <ArrowUpRight className="h-3 w-3" />
              <span className="tabular-nums">{formatVnd(remaining)}</span>
            </span>
            <span className="h-3 w-px bg-border" />
            <span className="flex items-center gap-1 text-accent">
              <ArrowDownRight className="h-3 w-3" />
              <span className="tabular-nums">{formatVnd(credit)}</span>
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
