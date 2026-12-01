"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, Clock, Pencil, Send, XCircle } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import { Badge } from "@/components/members/ui/badge";
import { CashOutForm } from "@/components/CashOutForm";
import { cashOutApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { statusLabel } from "@/components/finance/helpers/finance-status";
import { formatVnd } from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import { isStaffRole } from "@/lib/helpers/roles";
import {
  getCashOutMemberSlots,
  hasExtraSlots,
} from "@/components/cash-out/helpers/cash-out-helpers";
import { memberSlotsHeld } from "./portal-slots";
import type {
  CashOutResponse,
  CashOutUpdate,
} from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";

export function PortalExpenseDetail({
  expense,
  memberId,
  memberRole,
  members,
  onClose,
  onChanged,
}: {
  expense: CashOutResponse | null;
  memberId: string;
  memberRole: string;
  members: MemberResponse[];
  onClose: () => void;
  onChanged?: () => void;
}) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [data, setData] = useState<CashOutResponse | null>(expense);
  const [isVoting, setIsVoting] = useState(false);
  const [isResending, setIsResending] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  useEffect(() => {
    setData(expense);
  }, [expense]);

  const current = data;

  const voterIds = current
    ? Array.from(
        new Set(
          current.line_items.flatMap((line) =>
            line.splits
              .filter((split) => split.share_amount > 0)
              .map((split) => split.member_id),
          ),
        ),
      )
    : [];
  const myDecision = current?.approvals.find(
    (approval) => approval.member_id === memberId,
  )?.decision;
  const isVoter = voterIds.includes(memberId);
  const canVote =
    current?.status === "pending_approval" && isVoter && !myDecision;

  const vote = async (decision: "approve" | "reject") => {
    if (!current) return;
    setIsVoting(true);
    try {
      const updated =
        decision === "approve"
          ? await cashOutApi.approve(current.tenant_id, current.id)
          : await cashOutApi.reject(current.tenant_id, current.id);
      setData(updated);
      toast.success(
        t(
          decision === "approve"
            ? "cashOut.detail.toast.voteApproveSuccess"
            : "cashOut.detail.toast.voteRejectSuccess",
        ),
      );
      onChanged?.();
    } catch (error) {
      toast.error(
        t(
          decision === "approve"
            ? "cashOut.detail.toast.voteApproveFailed"
            : "cashOut.detail.toast.voteRejectFailed",
        ),
      );
      console.error(error);
    } finally {
      setIsVoting(false);
    }
  };

  const nameOf = (id: string) =>
    members.find((member) => member.id === id)?.name ?? "—";

  const canEdit = Boolean(
    current &&
      (current.status === "pending_approval" || current.status === "open") &&
      (current.paid_by === memberId ||
        current.created_by === memberId ||
        isStaffRole(memberRole)),
  );

  const canResendNotifications = Boolean(
    current &&
      current.status === "closed" &&
      (current.paid_by === memberId || current.created_by === memberId),
  );

  const resendNotifications = async () => {
    if (!current || !canResendNotifications) return;
    if (!window.confirm(t("cashOut.detail.resendNotificationsConfirm"))) return;
    setIsResending(true);
    try {
      await cashOutApi.resendNotifications(current.tenant_id, current.id);
      toast.success(t("cashOut.detail.toast.resendNotificationsSuccess"));
    } catch (error) {
      console.error(error);
      toast.error(t("cashOut.detail.toast.resendNotificationsFailed"));
    } finally {
      setIsResending(false);
    }
  };

  const saveEdit = async (payload: CashOutUpdate) => {
    if (!current) return;
    try {
      const updated = await cashOutApi.update(current.tenant_id, current.id, payload);
      setData(updated);
      setIsEditing(false);
      toast.success(t("cashOut.detail.toast.updateSuccess"));
      onChanged?.();
    } catch (error) {
      console.error(error);
      toast.error(t("cashOut.form.toast.fillRequired"));
    }
  };

  const myShare =
    current?.line_items.reduce(
      (total, line) =>
        total +
        (line.splits.find((split) => split.member_id === memberId)
          ?.share_amount ?? 0),
      0,
    ) ?? 0;
  const mySlots = current
    ? getCashOutMemberSlots(current).get(memberId)
    : undefined;
  const iHoldExtraSlots = hasExtraSlots(mySlots);

  return (
    <>
      <Dialog
        open={expense != null}
        onOpenChange={(open) => {
          if (!open) {
            setIsEditing(false);
            onClose();
          }
        }}
      >
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg rounded-2xl">
        {current ? (
          <>
            <DialogHeader>
              <DialogTitle>
                {current.title || t("share.portal.expenseDetails")}
              </DialogTitle>
              <DialogDescription>
                {new Date(current.created_at).toLocaleDateString(intlLocale)} ·{" "}
                {statusLabel(current.status, "cashout", t)} · {current.category}
              </DialogDescription>
            </DialogHeader>

            <div className="flex flex-wrap gap-2">
              {canEdit ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-9 rounded-lg"
                  onClick={() => setIsEditing(true)}
                >
                  <Pencil className="mr-1.5 h-3.5 w-3.5" />
                  {t("cashOut.detail.editDetails")}
                </Button>
              ) : null}
              {canResendNotifications ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-9 rounded-lg"
                  disabled={isResending}
                  onClick={() => void resendNotifications()}
                >
                  <Send className="mr-1.5 h-3.5 w-3.5" />
                  {t("cashOut.detail.resendNotifications")}
                </Button>
              ) : null}
            </div>

            <div className="grid grid-cols-2 gap-3 rounded-xl bg-muted/40 p-3 text-sm">
              <div>
                <p className="text-[11px] text-muted-foreground">
                  {t("share.portal.total")}
                </p>
                <p className="font-semibold tabular-nums">
                  {formatVnd(current.total_amount)}
                </p>
              </div>
              <div>
                <p className="text-[11px] text-muted-foreground">
                  {t("share.portal.yourShare")}
                </p>
                <p className="font-semibold tabular-nums">
                  {formatVnd(myShare)}
                </p>
                {iHoldExtraSlots ? (
                  <p className="mt-0.5 text-[11px] font-medium text-primary">
                    {memberSlotsHeld(mySlots!, t)}
                  </p>
                ) : null}
              </div>
              <div className="col-span-2">
                <p className="text-[11px] text-muted-foreground">
                  {t("share.portal.paidBy")}
                </p>
                <p className="font-medium">{nameOf(current.paid_by)}</p>
              </div>
            </div>

            <div className="space-y-3">
              <h3 className="text-xs font-semibold text-muted-foreground">
                {t("share.portal.lineItems")}
              </h3>
              {current.line_items.map((line) => (
                <div
                  key={line.id}
                  className="rounded-xl border border-border/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-medium">
                      {line.description}
                      <span className="ml-1 text-xs text-muted-foreground">
                        ×{line.quantity}
                      </span>
                    </p>
                    <p className="text-sm font-semibold tabular-nums">
                      {formatVnd(line.amount)}
                    </p>
                  </div>
                  <p className="mt-2 text-[11px] text-muted-foreground">
                    {t("share.portal.splitBetween")}
                  </p>
                  <ul className="mt-1 space-y-1">
                    {line.splits.map((split) => {
                      const slots = split.slot_count ?? 1;
                      return (
                        <li
                          key={split.id}
                          className="flex items-center justify-between text-xs"
                        >
                          <span
                            className={
                              split.member_id === memberId
                                ? "font-medium text-foreground"
                                : "text-muted-foreground"
                            }
                          >
                            {nameOf(split.member_id)}
                            {slots > 1 ? (
                              <span
                                className="ml-1 rounded-sm bg-primary/10 px-1 text-[10px] font-semibold text-primary"
                                title={t("share.portal.slotsHeld", {
                                  count: slots,
                                })}
                              >
                                ×{slots}
                              </span>
                            ) : null}
                          </span>
                          <span className="tabular-nums">
                            {formatVnd(split.share_amount)}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </div>

            {current.status === "pending_approval" ? (
              <div className="space-y-2 rounded-xl border border-border/60 p-3">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold text-muted-foreground">
                    {t("cashOut.detail.approval.title")}
                  </h3>
                  <span className="text-xs text-muted-foreground">
                    {t("cashOut.detail.approval.progress", {
                      approved: current.approvals_count,
                      required: current.approvals_required,
                    })}
                  </span>
                </div>
                <ul className="space-y-1">
                  {voterIds.map((id) => {
                    const decision = current.approvals.find(
                      (approval) => approval.member_id === id,
                    )?.decision;
                    return (
                      <li
                        key={id}
                        className="flex items-center justify-between text-xs"
                      >
                        <span className="text-muted-foreground">{nameOf(id)}</span>
                        {decision === "approve" ? (
                          <Badge variant="success" className="gap-1">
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
                      </li>
                    );
                  })}
                </ul>
                {canVote ? (
                  <div className="flex gap-2 pt-1">
                    <Button
                      className="h-8 flex-1 rounded-lg"
                      disabled={isVoting}
                      onClick={() => vote("approve")}
                    >
                      {t("cashOut.detail.approval.approve")}
                    </Button>
                    <Button
                      variant="destructive"
                      className="h-8 flex-1 rounded-lg"
                      disabled={isVoting}
                      onClick={() => vote("reject")}
                    >
                      {t("cashOut.detail.approval.reject")}
                    </Button>
                  </div>
                ) : null}
              </div>
            ) : null}

            {current.notes ? (
              <div className="space-y-1">
                <h3 className="text-xs font-semibold text-muted-foreground">
                  {t("share.portal.notes")}
                </h3>
                <p className="text-sm text-muted-foreground">
                  {current.notes}
                </p>
              </div>
            ) : null}
          </>
        ) : null}
      </DialogContent>
    </Dialog>

      <Dialog open={isEditing} onOpenChange={setIsEditing}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl rounded-2xl">
          <DialogHeader>
            <DialogTitle>{t("cashOut.detail.editDialogTitle")}</DialogTitle>
            <DialogDescription>
              {t("cashOut.detail.editDialogSubtitle")}
            </DialogDescription>
          </DialogHeader>
          {current && (
            <CashOutForm
              tenantId={current.tenant_id}
              initialData={current}
              members={members}
              submitLabel={t("cashOut.form.submitUpdate")}
              onSubmit={async (payload) => {
                await saveEdit(payload as CashOutUpdate);
              }}
              onCancel={() => setIsEditing(false)}
            />
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
