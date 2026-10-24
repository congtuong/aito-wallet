import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { formatVnd } from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutSummaryStatsProps {
  cashOut: CashOutResponse;
  getMemberName: (memberId: string) => string;
  t: Translate;
}

/** Summary card — total amount, payer, category and creation date. */
export function CashOutSummaryStats({
  cashOut,
  getMemberName,
  t,
}: CashOutSummaryStatsProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);

  return (
    <Card className="animate-stats border border-border bg-card">
      <CardContent className="p-5">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("cashOut.detail.totalAmount")}
            </p>
            <p className="text-xl font-semibold text-primary">
              {formatVnd(cashOut.total_amount)}
            </p>
          </div>
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("cashOut.detail.paidBy")}
            </p>
            <p className="text-sm font-medium text-foreground">
              {getMemberName(cashOut.paid_by)}
            </p>
          </div>
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("cashOut.detail.category")}
            </p>
            <Badge
              variant="outline"
              className="font-medium capitalize px-2 py-0 h-5 rounded-md"
            >
              {cashOut.category}
            </Badge>
          </div>
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("cashOut.detail.created")}
            </p>
            <p className="text-sm font-medium text-foreground">
              {new Date(cashOut.created_at).toLocaleDateString(intlLocale)}
            </p>
          </div>
        </div>
        {cashOut.notes && (
          <div className="mt-4 pt-3 border-t border-border">
            <p className="text-sm italic text-muted-foreground">
              {cashOut.notes}
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
