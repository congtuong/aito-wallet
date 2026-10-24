"use client";

import { useState } from "react";
import { RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { MemberActionDialog } from "@/components/members/ui/member-action-dialog";
import { memberApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";

interface RestoreMemberDialogProps {
  tenantId: string;
  memberId: string;
  memberName: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onRestored: () => void;
}

// Confirm dialog before calling POST /restore. On success, fires `onRestored`
// so the parent (panel or page) can refresh and dismiss. On error, surfaces
// the backend message verbatim (e.g. phone collision hint).
export function RestoreMemberDialog({
  tenantId,
  memberId,
  memberName,
  open,
  onOpenChange,
  onRestored,
}: RestoreMemberDialogProps) {
  const { t } = useLocale();
  const [submitting, setSubmitting] = useState(false);

  const handleConfirm = async () => {
    setSubmitting(true);
    try {
      await memberApi.restore(tenantId, memberId);
      toast.success(t("members.archive.restored") || "Member restored");
      onOpenChange(false);
      onRestored();
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message ||
        t("members.archive.restoreFailed") ||
        "Failed to restore";
      toast.error(message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <MemberActionDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("members.archive.restoreTitle") || "Restore member"}
      description={
        t("members.archive.restoreConfirm") ||
        "Restore this member? All history will be available again."
      }
      icon={RotateCcw}
      confirmLabel={t("members.archive.confirm") || "Restore"}
      cancelLabel={t("members.archive.cancel")}
      onConfirm={handleConfirm}
      isPending={submitting}
    >
      <div className="rounded-md border border-border bg-muted/30 px-3 py-2 text-sm font-medium">
        {memberName}
      </div>
    </MemberActionDialog>
  );
}
