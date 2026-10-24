"use client";

import Link from "next/link";
import { useRef } from "react";
import gsap from "gsap";
import { useEffect } from "react";
import { CalendarClock, ListChecks, QrCode, Sparkles } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { useLocale } from "@/components/members/context/locale-context";
import { E } from "@/lib/motion/tokens";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import type { RecurringCashOutResponse } from "@/components/finance/types/recurring";
import type { TransferResponse } from "@/components/transactions/types/transfer";

interface ActionQueueProps {
  tenantId: string;
  /** count of pending settlements for the current user */
  pendingSettlementCount: number;
  /** transfers that need the current user's confirmation */
  pendingTransfers: TransferResponse[];
  /** upcoming recurring cash-outs */
  upcomingRecurring: RecurringCashOutResponse[];
}

export function ActionQueue({
  tenantId,
  pendingSettlementCount,
  pendingTransfers,
  upcomingRecurring,
}: ActionQueueProps) {
  const { t } = useLocale();
  const ref = useRef<HTMLDivElement>(null);

  const total =
    pendingSettlementCount + pendingTransfers.length + upcomingRecurring.length;

  useEffect(() => whenMotionAllowed(() => {
    if (!ref.current) return;
    const ctx = gsap.context(() => {
      const items = ref.current?.querySelectorAll("[data-queue-item]");
      if (items && items.length > 0) {
        gsap.fromTo(
          items,
          { x: -8, opacity: 0 },
          { x: 0, opacity: 1, stagger: 0.04, duration: 0.35, ease: E.quart },
        );
      }
    }, ref);
    return () => ctx.revert();
  }), [total]);

  if (total === 0) {
    return (
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-5 space-y-3">
 <p className="text-xs font-medium text-muted-foreground flex items-center gap-2">
            <Sparkles className="h-3.5 w-3.5" />
            {t("dashboard.queue.title")}
          </p>
          <EmptyState
            title={t("dashboard.queue.empty")}
            primaryCta={{
              label: t("dashboard.queue.settleCta"),
              href: `/t/${tenantId}/finance`,
            }}
            icon={<Sparkles className="h-6 w-6" />}
          />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="rounded-xl border border-border bg-card overflow-hidden">
      <CardContent className="p-5 space-y-3">
 <p className="text-xs font-medium text-muted-foreground flex items-center gap-2">
          <ListChecks className="h-3.5 w-3.5" />
          {t("dashboard.queue.title")}
        </p>

        <div ref={ref} className="space-y-2">
          {pendingSettlementCount > 0 && (
            <div
              data-queue-item
              className="flex items-center justify-between gap-3 p-3 rounded-lg border border-border hover:bg-muted/30 transition-colors"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="h-9 w-9 rounded-lg bg-muted flex items-center justify-center text-muted-foreground shrink-0">
                  <QrCode className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium">
                    {t("dashboard.queue.pendingSettlement", {
                      count: pendingSettlementCount,
                    })}
                  </p>
                </div>
              </div>
              <Link href={`/t/${tenantId}/finance?tab=settle`}>
                <Button variant="outline" size="sm" className="h-8 rounded-lg">
                  {t("dashboard.queue.settleCta")}
                </Button>
              </Link>
            </div>
          )}

          {pendingTransfers.length > 0 && (
            <div
              data-queue-item
              className="flex items-center justify-between gap-3 p-3 rounded-lg border border-border hover:bg-muted/30 transition-colors"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="h-9 w-9 rounded-lg bg-muted flex items-center justify-center text-muted-foreground shrink-0">
                  <ListChecks className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium">
                    {t("dashboard.queue.pendingTransfers", {
                      count: pendingTransfers.length,
                    })}
                  </p>
                  <p className="text-xs text-muted-foreground truncate">
                    {pendingTransfers[0].from_member_name} →{" "}
                    {pendingTransfers[0].to_member_name}
                  </p>
                </div>
              </div>
              <Link href={`/t/${tenantId}/finance?tab=transfers`}>
                <Button variant="outline" size="sm" className="h-8 rounded-lg">
                  {t("dashboard.queue.settleCta")}
                </Button>
              </Link>
            </div>
          )}

          {upcomingRecurring.length > 0 && (
            <div
              data-queue-item
              className="flex items-center justify-between gap-3 p-3 rounded-lg border border-border hover:bg-muted/30 transition-colors"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="h-9 w-9 rounded-lg bg-muted flex items-center justify-center text-muted-foreground shrink-0">
                  <CalendarClock className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate">
                    {t("dashboard.queue.upcomingRecurring", {
                      count: upcomingRecurring.length,
                    })}
                    {upcomingRecurring[0]?.next_run && (
                      <span className="text-muted-foreground font-normal">
                        {" "}
                        · {upcomingRecurring[0].title}
                      </span>
                    )}
                  </p>
                </div>
              </div>
              <Link href={`/t/${tenantId}/finance?tab=recurring`}>
                <Button variant="outline" size="sm" className="h-8 rounded-lg">
                  {t("dashboard.queue.viewCta")}
                </Button>
              </Link>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
