import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { formatVnd } from "@/lib/api";
import { Link as LinkIcon } from "lucide-react";
import { getLineItemParticipantIds } from "@/components/cash-out/helpers/cash-out-helpers";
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
        {lineItems.map((item: CashOutLineItemResponse) => (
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
            <div className="mt-2 pt-2 border-t border-border flex flex-wrap gap-1">
              <span className="text-xs text-muted-foreground mr-1">
                {t("cashOut.detail.splitAmong")}
              </span>
              {getLineItemParticipantIds(item).map((pid) => (
                <Badge
                  key={pid}
                  variant="secondary"
                  className="text-[10px] min-h-4 px-1.5 rounded-sm font-normal"
                >
                  {getMemberName(pid)}
                </Badge>
              ))}
            </div>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
