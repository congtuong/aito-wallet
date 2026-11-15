"use client";

import { useEffect, useState } from "react";
import { ExternalLink, Loader2, Pencil, ReceiptText } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { CashOutForm } from "@/components/CashOutForm";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { cashOutApi } from "@/lib/api";
import { formatVnd } from "@/lib/api";
import { statusLabel } from "@/components/finance/helpers/finance-status";
import { isStaffRole } from "@/lib/helpers/roles";
import type {
  CashOutResponse,
  CashOutUpdate,
} from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";

/**
 * The converted event's invoice, shown inline in the event sheet.
 *
 * Event detail carries only the cash-out id; the invoice itself is fetched so
 * the sheet can show the live status and amount without navigating to Finance.
 */
export function EventInvoiceCard({
  tenantId,
  cashOutId,
  currentMemberId,
  currentMemberRole,
  eventHostId,
  members,
  onOpenExpense,
  onChanged,
  t,
}: {
  tenantId: string;
  cashOutId: string;
  currentMemberId?: string;
  currentMemberRole?: string;
  eventHostId?: string;
  members: MemberResponse[];
  onOpenExpense?: (cashOutId: string) => void;
  onChanged?: () => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}) {
  const [invoice, setInvoice] = useState<CashOutResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    // Request state is mirrored from the external cash-out endpoint.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setIsLoading(true);
    setFailed(false);
    cashOutApi
      .get(tenantId, cashOutId)
      .then((data) => {
        if (!cancelled) setInvoice(data);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, cashOutId]);

  const open = () => {
    if (onOpenExpense) {
      onOpenExpense(cashOutId);
      return;
    }
    window.location.href = `/t/${tenantId}/finance?cashOut=${cashOutId}`;
  };

  const canEdit = Boolean(
    invoice &&
      currentMemberId &&
      (invoice.status === "pending_approval" || invoice.status === "open") &&
      (invoice.created_by === currentMemberId ||
        invoice.paid_by === currentMemberId ||
        eventHostId === currentMemberId ||
        isStaffRole(currentMemberRole)),
  );

  const saveEdit = async (payload: CashOutUpdate) => {
    if (!invoice) return;
    try {
      const updated = await cashOutApi.update(tenantId, invoice.id, payload);
      setInvoice(updated);
      setIsEditing(false);
      toast.success(t("cashOut.detail.toast.updateSuccess"));
      onChanged?.();
    } catch (error) {
      console.error(error);
      toast.error(t("cashOut.form.toast.fillRequired"));
    }
  };

  return (
    <section className="overflow-hidden rounded-xl border border-primary/20 bg-primary/[0.04]">
      <div className="flex items-center gap-2 border-b border-primary/15 px-4 py-3">
        <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <ReceiptText className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <h4 className="text-sm font-semibold text-foreground">
            {t("events.invoice.title")}
          </h4>
          <p className="text-[11px] text-muted-foreground">
            {t("events.invoice.subtitle")}
          </p>
        </div>
      </div>

      <div className="px-4 py-3">
        {isLoading ? (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            {t("events.invoice.loading")}
          </p>
        ) : failed || !invoice ? (
          <p className="text-xs text-muted-foreground">
            {t("events.invoice.unavailable")}
          </p>
        ) : (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <p className="truncate text-sm font-medium text-foreground">
                  {invoice.title || t("events.invoice.title")}
                </p>
                <Badge variant="secondary" className="shrink-0 text-[10px]">
                  {statusLabel(invoice.status, "cashout", t)}
                </Badge>
              </div>
              <p className="mt-1 text-lg font-semibold tabular-nums text-foreground">
                {formatVnd(invoice.total_amount)}
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap items-center gap-2 self-start sm:self-auto">
              {canEdit && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-9 bg-background"
                  onClick={() => setIsEditing(true)}
                >
                  <Pencil className="mr-1.5 h-3.5 w-3.5" />
                  {t("events.invoice.edit")}
                </Button>
              )}
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-9 bg-background"
                onClick={open}
              >
                <ExternalLink className="mr-1.5 h-3.5 w-3.5" />
                {t("events.invoice.open")}
              </Button>
            </div>
          </div>
        )}
      </div>

      <Dialog open={isEditing} onOpenChange={setIsEditing}>
        <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-2xl">
          <DialogHeader>
            <DialogTitle>{t("cashOut.detail.editDialogTitle")}</DialogTitle>
            <DialogDescription>
              {t("cashOut.detail.editDialogSubtitle")}
            </DialogDescription>
          </DialogHeader>
          {invoice && (
            <CashOutForm
              tenantId={tenantId}
              initialData={invoice}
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
    </section>
  );
}
