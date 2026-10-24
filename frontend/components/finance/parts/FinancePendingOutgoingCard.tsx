"use client";

import { Receipt } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { NumberTicker } from "@/components/motion/NumberTicker";
import type { Translate } from "./translate";

interface FinancePendingOutgoingCardProps {
  t: Translate;
  pendingOutgoing: number;
}

export function FinancePendingOutgoingCard({
  t,
  pendingOutgoing,
}: FinancePendingOutgoingCardProps) {
  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardContent className="p-4 md:p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
              {t("finance.summary.pendingOutgoing")}
            </p>
            <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
              <NumberTicker value={pendingOutgoing} />
            </p>
            <p className="text-xs text-muted-foreground">
              {pendingOutgoing === 0
                ? t("finance.summary.noOutgoing")
                : t("finance.summary.outgoingHint")}
            </p>
          </div>
          <div className="h-9 w-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center shrink-0">
            <Receipt className="h-4 w-4" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
