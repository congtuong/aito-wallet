import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { Badge } from "@/components/members/ui/badge";
import { CheckCircle2, Clock, XCircle } from "lucide-react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { Translate } from "./cash-out-detail-actions";

interface CashOutApprovalCardProps {
  cashOut: CashOutResponse;
  currentTenantMember: import("@/components/members/types/member").MemberResponse | null;
  isActionLoading: boolean;
  getMemberName: (memberId: string) => string;
  onApprove: () => void;
  onReject: () => void;
  t: Translate;
}

/**
 * The participant vote of a pending cash-out: who has a share, who has
 * decided, and the approve/reject actions for the current member.
 */
export function CashOutApprovalCard({
  cashOut,
  currentTenantMember,
  isActionLoading,
  getMemberName,
  onApprove,
  onReject,
  t,
}: CashOutApprovalCardProps) {
  const voterIds = Array.from(
    new Set(
      cashOut.line_items.flatMap((item) =>
        item.splits
          .filter((split) => split.share_amount > 0)
          .map((split) => split.member_id),
      ),
    ),
  );
  const decisions = new Map(
    cashOut.approvals.map((approval) => [
      approval.member_id,
      approval.decision,
    ]),
  );
  const isVoter = currentTenantMember
    ? voterIds.includes(currentTenantMember.id)
    : false;

  return (
    <Card className="animate-section border border-border">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium">
          {t("cashOut.detail.approval.title")}
        </CardTitle>
        <p className="text-xs text-muted-foreground">
          {t("cashOut.detail.approval.progress", {
            approved: cashOut.approvals_count,
            required: cashOut.approvals_required,
          })}
        </p>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="divide-y divide-border">
          {voterIds.map((memberId) => {
            const decision = decisions.get(memberId);
            return (
              <div
                key={memberId}
                className="flex items-center justify-between gap-3 py-2"
              >
                <span className="min-w-0 truncate text-sm">
                  {getMemberName(memberId)}
                  {memberId === currentTenantMember?.id
                    ? ` (${t("cashOut.detail.you")})`
                    : ""}
                </span>
                {decision === "approve" ? (
                  <Badge variant="secondary" className="gap-1">
                    <CheckCircle2 className="h-3 w-3" />
                    {t("cashOut.detail.approval.approve")}
                  </Badge>
                ) : decision === "reject" ? (
                  <Badge variant="destructive" className="gap-1">
                    <XCircle className="h-3 w-3" />
                    {t("cashOut.detail.approval.reject")}
                  </Badge>
                ) : (
                  <Badge variant="outline" className="gap-1">
                    <Clock className="h-3 w-3" />
                    {t("cashOut.detail.approval.pending")}
                  </Badge>
                )}
              </div>
            );
          })}
        </div>

        {isVoter && decisions.get(currentTenantMember!.id) === undefined ? (
          <div className="flex gap-2">
            <Button
              className="h-9 flex-1 rounded-lg"
              disabled={isActionLoading}
              onClick={onApprove}
            >
              <CheckCircle2 className="mr-2 h-4 w-4" />
              {t("cashOut.detail.approval.approve")}
            </Button>
            <Button
              variant="destructive"
              className="h-9 flex-1 rounded-lg"
              disabled={isActionLoading}
              onClick={onReject}
            >
              <XCircle className="mr-2 h-4 w-4" />
              {t("cashOut.detail.approval.reject")}
            </Button>
          </div>
        ) : null}

        {!isVoter ? (
          <p className="text-xs text-muted-foreground">
            {t("cashOut.detail.approval.adminHint")}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
