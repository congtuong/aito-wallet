import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import {
  Loader2,
  Users,
  Pencil,
  CheckCircle,
  Trash2,
  XCircle,
  Send,
} from "lucide-react";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { Translate } from "./cash-out-detail-actions";
import { isStaffRole } from "@/lib/helpers/roles";

interface CashOutManagementCardProps {
  cashOut: CashOutResponse;
  currentTenantMember: MemberResponse | null;
  isActionLoading: boolean;
  onTransferOwnership: () => void;
  onEdit: () => void;
  onResendNotifications: () => void;
  onCloseCashOut: () => void;
  onCancelCashOut: () => void;
  onDelete: () => void;
  t: Translate;
}

/** Management card — edit / close / cancel / delete and ownership transfer. */
export function CashOutManagementCard({
  cashOut,
  currentTenantMember,
  isActionLoading,
  onTransferOwnership,
  onEdit,
  onResendNotifications,
  onCloseCashOut,
  onCancelCashOut,
  onDelete,
  t,
}: CashOutManagementCardProps) {
  const isPending = cashOut.status === "pending_approval";
  const isOpen = cashOut.status === "open";
  const isActive = isPending || isOpen;
  const isClosed = cashOut.status === "closed";
  const isStaff = isStaffRole(currentTenantMember?.role);
  const canEdit =
    currentTenantMember &&
    (cashOut.paid_by === currentTenantMember.id ||
      cashOut.created_by === currentTenantMember.id ||
      isStaff);
  const isAdminOrOwner = isStaff;
  // Legacy open cash-outs keep the direct close path. A pending one closes
  // only through the override (admin) or the strict-majority vote.
  const canCloseNow =
    canEdit &&
    (isOpen ||
      isAdminOrOwner ||
      (cashOut.approvals_required > 0 &&
        cashOut.approvals_count >= cashOut.approvals_required));
  const canTransferOwnership =
    currentTenantMember &&
    (cashOut.paid_by === currentTenantMember.id ||
      currentTenantMember.role === "owner" ||
      currentTenantMember.role === "admin");
  const canResendNotifications =
    isClosed &&
    currentTenantMember &&
    (cashOut.paid_by === currentTenantMember.id ||
      cashOut.created_by === currentTenantMember.id);
  return (
    <Card className="animate-content-right border border-border">
      <CardHeader className="pb-3">
        <CardTitle className="text-base font-medium">
          {t("cashOut.detail.management")}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        {canTransferOwnership && (
          <Button
            onClick={onTransferOwnership}
            variant="outline"
            className="w-full justify-start rounded-lg h-9"
          >
            <Users className="mr-2 h-4 w-4" />
            {t("cashOut.detail.transferOwnership")}
          </Button>
        )}
        {isActive ? (
          <>
            {canEdit && (
              <Button
                onClick={onEdit}
                variant="outline"
                className="w-full justify-start rounded-lg h-9"
              >
                <Pencil className="mr-2 h-4 w-4" />
                {t("cashOut.detail.editDetails")}
              </Button>
            )}
            {canCloseNow && (
              <Button
                onClick={onCloseCashOut}
                disabled={isActionLoading}
                className="w-full h-9 rounded-lg"
              >
                {isActionLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <CheckCircle className="mr-2 h-4 w-4" />
                )}
                {t("cashOut.detail.closeAction")}
              </Button>
            )}
            {canEdit && (
              <Button
                onClick={onDelete}
                disabled={isActionLoading}
                variant="destructive"
                className="w-full h-9 rounded-lg"
              >
                {isActionLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Trash2 className="mr-2 h-4 w-4" />
                )}
                {t("cashOut.detail.deleteAction")}
              </Button>
            )}
            {canEdit && (
              <Button
                onClick={onCancelCashOut}
                disabled={isActionLoading}
                variant="outline"
                className="w-full h-9 rounded-lg"
              >
                {isActionLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <XCircle className="mr-2 h-4 w-4" />
                )}
                {t("cashOut.detail.cancelAction")}
              </Button>
            )}
          </>
        ) : isClosed ? (
          <>
            {canResendNotifications && (
              <Button
                onClick={onResendNotifications}
                disabled={isActionLoading}
                variant="outline"
                className="w-full justify-start rounded-lg h-9"
              >
                <Send className="mr-2 h-4 w-4" />
                {t("cashOut.detail.resendNotifications")}
              </Button>
            )}
            {canEdit && (
              <Button
                onClick={onCancelCashOut}
                disabled={isActionLoading}
                variant="destructive"
                className="w-full h-9 rounded-lg"
              >
                {isActionLoading ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <XCircle className="mr-2 h-4 w-4" />
                )}
                {t("cashOut.detail.cancelAction")}
              </Button>
            )}
          </>
        ) : (
          <div className="p-3 rounded-md bg-muted text-center italic text-xs text-muted-foreground">
            {t("cashOut.detail.statusInfo", {
              status: cashOut.status,
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
