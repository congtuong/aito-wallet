"use client";

import { useState } from "react";
import { RotateCcw, Loader2 } from "lucide-react";
import { toast } from "sonner";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { memberApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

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
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md rounded-xl border-border">
        <DialogHeader>
          <DialogTitle className="text-base font-semibold flex items-center gap-2">
            <RotateCcw className="h-4 w-4 text-primary" />
            {t("members.archive.restoreTitle") || "Restore member"}
          </DialogTitle>
          <DialogDescription>
            {t("members.archive.restoreConfirm") ||
              "Restore this member? All history will be available again."}
          </DialogDescription>
        </DialogHeader>

        <div className="rounded-md border border-border bg-muted/30 px-3 py-2 text-sm font-medium">
          {memberName}
        </div>

        <DialogFooter className="gap-2">
          <Button
            variant="outline"
            className="h-9 rounded-md"
            onClick={() => onOpenChange(false)}
            disabled={submitting}
          >
            {t("members.archive.cancel") || "Cancel"}
          </Button>
          <Button
            className="h-9 rounded-md"
            onClick={handleConfirm}
            disabled={submitting}
          >
            {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            {t("members.archive.confirm") || "Restore"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}