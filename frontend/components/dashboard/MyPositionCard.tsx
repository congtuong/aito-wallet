"use client";

import Link from "next/link";
import { ArrowDownRight, ArrowUpRight, CheckCircle2, QrCode } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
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
      className="overflow-hidden rounded-2xl border border-border/70 bg-card"
    >
      <CardContent className="flex h-full flex-col justify-between gap-5 p-5 md:p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("dashboard.myPosition.title")}
            </p>
            {isEven ? (
              <>
                <p className="text-2xl font-semibold tracking-tight text-foreground">
                  {t("dashboard.myPosition.allSettled")}
                </p>
                <p className="text-sm text-muted-foreground">
                  {t("dashboard.queue.empty")}
                </p>
              </>
            ) : (
              <>
                <p
                  className={`text-4xl font-semibold leading-none tracking-tight tabular-nums ${
                    isOwed ? "text-accent" : "text-destructive"
                  }`}
                >
                  {isOwed ? "+" : "-"}
                  <NumberTicker
                    value={Math.abs(myNetPosition)}
                    format={formatVnd}
                  />
                </p>
                <p className="text-sm text-muted-foreground">
                  {isOwed
                    ? t("dashboard.myPosition.youAreOwed")
                    : t("dashboard.myPosition.youOwe")}
                </p>
              </>
            )}
          </div>

          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${
              isOwed
                ? "bg-accent/10 text-accent"
                : isEven
                  ? "bg-muted text-muted-foreground"
                  : "bg-destructive/10 text-destructive"
            }`}
          >
            {isEven ? (
              <CheckCircle2 className="h-5 w-5" />
            ) : isOwed ? (
              <ArrowDownRight className="h-5 w-5" />
            ) : (
              <ArrowUpRight className="h-5 w-5" />
            )}
          </div>
        </div>

        {!isEven && (
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl border border-border/60 bg-background/40 px-3 py-2.5">
              <p className="text-xs text-muted-foreground">
                {t("dashboard.myPosition.toReceive", { amount: "" }).trim()}
              </p>
              <p className="mt-0.5 font-semibold text-accent tabular-nums">
                {formatVnd(myCredit)}
              </p>
            </div>
            <div className="rounded-xl border border-border/60 bg-background/40 px-3 py-2.5">
              <p className="text-xs text-muted-foreground">
                {t("dashboard.myPosition.toPay", { amount: "" }).trim()}
              </p>
              <p className="mt-0.5 font-semibold text-destructive tabular-nums">
                {formatVnd(myRemainingAmount)}
              </p>
            </div>
          </div>
        )}

        <div>
          <Link href={`/t/${tenantId}/finance?tab=settle`}>
            <Button
              variant={isEven ? "outline" : "default"}
              className="h-9 w-full rounded-lg sm:w-auto"
            >
              <QrCode className="mr-2 h-4 w-4" />
              {t("dashboard.myPosition.settleCta")}
            </Button>
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
