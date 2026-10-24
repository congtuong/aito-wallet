"use client";

import { Hourglass } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { NumberTicker } from "@/components/motion/NumberTicker";
import type { Translate } from "./translate";

interface FinanceActiveSettlementsCardProps {
  t: Translate;
  activeSettlements: number;
  awaitingVerification: number;
}

export function FinanceActiveSettlementsCard({
  t,
  activeSettlements,
  awaitingVerification,
}: FinanceActiveSettlementsCardProps) {
  return (
    <Card className="rounded-xl border border-border bg-card">
      <CardContent className="p-4 md:p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
              {t("finance.summary.activeSettlements")}
            </p>
            <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
              <NumberTicker value={activeSettlements} />
            </p>
            <p className="text-xs text-muted-foreground">
              {awaitingVerification > 0
                ? t("finance.summary.awaitingVerificationHint", {
                    count: awaitingVerification,
                  })
                : t("finance.summary.allCaughtUp")}
            </p>
          </div>
          <div className="h-9 w-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center shrink-0">
            <Hourglass className="h-4 w-4" />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
