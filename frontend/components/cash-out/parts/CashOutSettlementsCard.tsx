import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { formatVnd } from "@/lib/api";
import { Loader2, Send } from "lucide-react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { getCashOutTransferStatusColor } from "./cash-out-detail-helpers";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutSettlementsCardProps {
  cashOut: CashOutResponse;
  transfers: TransferResponse[];
  currentTenantMemberId?: string;
  isActionLoading: boolean;
  getMemberName: (memberId: string) => string;
  onShowQr: (transferId: string) => void;
  onApprove: (transferId: string) => void;
  onReject: (transferId: string) => void;
  t: Translate;
}

/** Settlement transfers owed for this cash-out, with the pay/approve actions. */
export function CashOutSettlementsCard({
  cashOut,
  transfers,
  currentTenantMemberId,
  isActionLoading,
  getMemberName,
  onShowQr,
  onApprove,
  onReject,
  t,
}: CashOutSettlementsCardProps) {
  const { locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const settlementTransfers = transfers
    .filter(
      (transfer) =>
        transfer.cash_out_id === cashOut.id &&
        transfer.status !== "cancelled" &&
        transfer.status !== "rejected",
    )
    .sort((left, right) => {
      if (left.status === right.status) {
        return (
          new Date(left.created_at).getTime() -
          new Date(right.created_at).getTime()
        );
      }
      return left.status === "pending" ? -1 : 1;
    });
  const canPayThisTransfer = (transfer: TransferResponse) =>
    currentTenantMemberId === transfer.from_member_id &&
    (transfer.status === "pending" || transfer.status === "partially_paid");

  return (
    <Card className="border border-border h-full">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium flex items-center gap-2">
          <Send className="h-4 w-4 text-primary" />
          {t("cashOut.detail.settlements")}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1 custom-scrollbar">
          {settlementTransfers.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-center space-y-2">
              <Loader2 className="h-6 w-6 text-muted-foreground" />
              <p className="text-xs text-muted-foreground">
                {t("cashOut.detail.pendingClosure")}
              </p>
            </div>
          ) : (
            settlementTransfers.map((transfer) => (
              <div
                key={transfer.id}
                className="rounded-lg border border-border bg-card p-3 hover:bg-muted/30 transition-colors"
              >
                <div className="mb-2 flex items-start justify-between gap-2">
                  <div className="flex min-w-0 items-center gap-1 text-xs">
                    <span className="min-w-0 truncate font-medium text-primary">
                      {getMemberName(transfer.from_member_id)}
                    </span>
                    <span className="shrink-0 text-muted-foreground">→</span>
                    <span className="min-w-0 truncate font-medium text-foreground">
                      {getMemberName(transfer.to_member_id)}
                    </span>
                  </div>
                  <Badge
                    variant="outline"
                    className={`shrink-0 text-[10px] min-h-4 py-0 rounded-sm ${getCashOutTransferStatusColor(transfer.status)}`}
                  >
                    {t(`finance.status.transfer.${transfer.status}`)}
                  </Badge>
                </div>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between sm:gap-3">
                  <div className="min-w-0">
                    <span className="font-semibold text-foreground">
                      {formatVnd(transfer.remaining_amount)}
                    </span>
                    {transfer.paid_amount > 0 && (
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {t("settlement.qr.alreadyPaid", {
                          amount: formatVnd(transfer.paid_amount),
                        })}
                      </p>
                    )}
                    {!transfer.paid_amount && (
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {transfer.completed_at
                          ? `${t("cashOut.detail.completed")} ${new Date(transfer.completed_at).toLocaleString(intlLocale)}`
                          : t("cashOut.detail.awaitingSettlement")}
                      </p>
                    )}
                  </div>
                  {canPayThisTransfer(transfer) ? (
                    <Button
                      size="sm"
                      className="h-8 rounded-md"
                      onClick={() => onShowQr(transfer.id)}
                    >
                      {t("cashOut.detail.qrCode")}
                    </Button>
                  ) : transfer.status === "progressing" &&
                    currentTenantMemberId === transfer.to_member_id ? (
                    <div className="flex flex-wrap gap-1">
                      <Button
                        size="sm"
                        className="h-8 rounded-md"
                        onClick={() => onApprove(transfer.id)}
                        disabled={isActionLoading}
                      >
                        {isActionLoading ? (
                          <Loader2 className="h-3 w-3 animate-spin mr-1" />
                        ) : null}
                        {t("cashOut.detail.confirm")}
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        className="h-8 rounded-md"
                        onClick={() => onReject(transfer.id)}
                        disabled={isActionLoading}
                      >
                        {t("cashOut.detail.reject")}
                      </Button>
                    </div>
                  ) : transfer.status === "progressing" ? (
                    <Badge
                      variant="outline"
                      className="text-primary border-primary/20 rounded-md"
                    >
                      {t("cashOut.detail.waitingConfirmation")}
                    </Badge>
                  ) : null}
                </div>
              </div>
            ))
          )}
        </div>
      </CardContent>
    </Card>
  );
}
