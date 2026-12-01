import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { formatVnd } from "@/lib/api";
import { Link as LinkIcon } from "lucide-react";
import type { CashOutLineItemResponse } from "@/components/cash-out/types/cash-out";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutLineItemsCardProps {
  lineItems: CashOutLineItemResponse[];
  getMemberName: (memberId: string) => string;
  t: Translate;
}

/** Invoice details card — one row per line item with its split participants. */
export function CashOutLineItemsCard({
  lineItems,
  getMemberName,
  t,
}: CashOutLineItemsCardProps) {
  return (
    <Card className="animate-content-left border border-border">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium flex items-center gap-2">
          <LinkIcon className="h-4 w-4 text-primary" />
          {t("cashOut.detail.invoiceDetails")}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        {lineItems.map((item: CashOutLineItemResponse) => {
          const slotTotal = item.splits.reduce(
            (total, split) => total + (split.slot_count ?? 1),
            0,
          );
          return (
            <div
              key={item.id}
              className="rounded-lg bg-muted/30 p-3 border border-border transition-colors hover:bg-muted/50"
            >
              <div className="flex justify-between items-start gap-3">
                <div className="min-w-0">
                  <p className="font-medium text-sm text-foreground">
                    {item.description}
                  </p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {item.quantity} × {formatVnd(item.unit_price)}
                  </p>
                </div>
                <p className="font-semibold text-sm text-foreground shrink-0">
                  {formatVnd(item.amount)}
                </p>
              </div>
              <div className="mt-2 space-y-1 border-t border-border pt-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-muted-foreground">
                    {t("cashOut.detail.splitAmong")}
                  </span>
                  {slotTotal > item.splits.length ? (
                    <span className="text-[10px] text-muted-foreground">
                      {t("cashOut.detail.slots", { count: slotTotal })}
                    </span>
                  ) : null}
                </div>
                {item.splits.map((split) => {
                  const slots = split.slot_count ?? 1;
                  return (
                    <div
                      key={split.id}
                      data-testid={`line-split-${split.id}`}
                      className="flex items-center justify-between gap-3 text-xs"
                    >
                      <span className="min-w-0 truncate text-muted-foreground">
                        {getMemberName(split.member_id)}
                      </span>
                      <span className="flex shrink-0 items-center gap-2">
                        {slots > 1 ? (
                          <Badge
                            variant="secondary"
                            title={t("cashOut.detail.slotCount", {
                              count: slots,
                            })}
                            className="min-h-4 rounded-sm px-1.5 text-[10px] font-medium text-primary"
                          >
                            {t("cashOut.detail.slots", { count: slots })}
                          </Badge>
                        ) : null}
                        <span className="tabular-nums text-foreground">
                          {formatVnd(split.share_amount)}
                        </span>
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
