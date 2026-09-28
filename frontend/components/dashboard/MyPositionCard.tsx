"use client";

import Link from "next/link";
import { ArrowDownRight, ArrowUpRight, CheckCircle2, QrCode } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import { NumberTicker } from "@/components/motion/NumberTicker";

interface MyPositionCardProps {
  tenantId: string;
  myRemainingAmount: number;
  myCredit: number;
  /** user-visible net: credit - remaining_debt; >0 means others owe you, <0 you owe */
  myNetPosition: number;
}

export function MyPositionCard({
  tenantId,
  myRemainingAmount,
  myCredit,
  myNetPosition,
}: MyPositionCardProps) {
  const { t } = useLocale();
  const isOwed = myNetPosition > 0;
  const isEven = myNetPosition === 0;

  return (
    <Card
      data-portfolio-card
      className="rounded-xl border border-border bg-card overflow-hidden"
    >
      <CardContent className="p-5 md:p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
              {t("dashboard.myPosition.title")}
            </p>
            <p
              className={`text-3xl md:text-4xl font-semibold tracking-tight tabular-nums ${
                isOwed
                  ? "text-emerald-600 dark:text-emerald-400"
                  : isEven
                    ? "text-foreground"
                    : "text-destructive"
              }`}
            >
              {isEven ? (
                t("dashboard.myPosition.allSettled")
              ) : (
                <>
                  {isOwed ? "+" : "-"}
                  <NumberTicker value={Math.abs(myNetPosition)} format={formatVnd} />
                </>
              )}
            </p>
            {!isEven && (
              <p className="text-sm text-muted-foreground">
                {isOwed
                  ? t("dashboard.myPosition.youAreOwed")
                  : t("dashboard.myPosition.youOwe")}
              </p>
            )}
          </div>

          <div
            className={`h-12 w-12 rounded-xl flex items-center justify-center shrink-0 ${
              isOwed
                ? "bg-emerald-500/10 text-emerald-600"
                : isEven
                  ? "bg-muted text-muted-foreground"
                  : "bg-destructive/10 text-destructive"
            }`}
          >
            {isEven ? (
              <CheckCircle2 className="h-6 w-6" />
            ) : isOwed ? (
              <ArrowDownRight className="h-6 w-6" />
            ) : (
              <ArrowUpRight className="h-6 w-6" />
            )}
          </div>
        </div>

        {!isEven && (
          <div className="mt-5 grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg border border-border bg-muted/30 px-3 py-2">
              <p className="text-xs text-muted-foreground">
                {t("dashboard.myPosition.toReceive", { amount: "" }).trim()}
              </p>
              <p className="font-medium text-emerald-600 tabular-nums">
                {formatVnd(myCredit)}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-muted/30 px-3 py-2">
              <p className="text-xs text-muted-foreground">
                {t("dashboard.myPosition.toPay", { amount: "" }).trim()}
              </p>
              <p className="font-medium text-destructive tabular-nums">
                {formatVnd(myRemainingAmount)}
              </p>
            </div>
          </div>
        )}

        <div className="mt-5">
          <Link href={`/t/${tenantId}/finance?tab=settle`}>
            <Button className="h-9 rounded-lg w-full sm:w-auto">
              <QrCode className="mr-2 h-4 w-4" />
              {t("dashboard.myPosition.settleCta")}
            </Button>
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
