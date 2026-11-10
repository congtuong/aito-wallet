"use client";

import { useEffect, useState } from "react";
import { GitMerge, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { memberApi } from "@/components/members/api/member";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  tenantId: string;
  /** The member that will be archived and absorbed. */
  source: MemberResponse | null;
  /** Active members offered as the survivor. */
  members: MemberResponse[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onMerged: () => void;
}

/**
 * Admin repair for a duplicate/ghost row.
 *
 * The source row is the one that goes away; the selected target survives
 * and receives the source's expenses, transfers, line shares, notes,
 * event votes, settlement batches, and chat sessions. The source is
 * archived with ``merged_into:<target>`` — it cannot be restored.
 */
export function MergeMemberDialog({
  tenantId,
  source,
  members,
  open,
  onOpenChange,
  onMerged,
}: Props) {
  const { t } = useLocale();
  const [targetId, setTargetId] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setTargetId("");
  }, [source?.id]);

  if (!source) {
    return null;
  }

  // Two different sign-in accounts cannot be merged; only ghosts (or a
  // duplicate row for the same account) are valid survivors for a linked
  // source.
  const targets = members.filter((member) => {
    if (member.id === source.id) return false;
    if (
      source.user_id &&
      member.user_id &&
      member.user_id !== source.user_id
    ) {
      return false;
    }
    return true;
  });
  const canMerge = Boolean(targetId) && !isSubmitting;

  const handleMerge = async () => {
    if (!targetId) return;
    setIsSubmitting(true);
    try {
      await memberApi.merge(tenantId, source.id, targetId);
      toast.success(t("members.merge.success"));
      onMerged();
      onOpenChange(false);
    } catch (error) {
      toast.error(
        error instanceof Error ? error.message : t("members.merge.failed"),
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="sm:max-w-md rounded-2xl"
        data-testid="merge-member-dialog"
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <GitMerge className="h-4 w-4 text-primary" aria-hidden="true" />
            {t("members.merge.title")}
          </DialogTitle>
          <DialogDescription>
            {t("members.merge.description", { source: source.name })}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-2">
          <div className="rounded-xl border border-border/70 bg-muted/30 p-3">
            <p className="text-xs font-medium text-muted-foreground">
              {t("members.merge.sourceLabel")}
            </p>
            <p className="text-sm font-semibold text-foreground">
              {source.name}
            </p>
            <p className="text-xs text-muted-foreground">
              {source.user_id
                ? t("members.merge.linkedAccount")
                : t("members.merge.ghostAccount")}
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="merge-target">
              {t("members.merge.targetLabel")}
            </Label>
            <Select value={targetId} onValueChange={setTargetId}>
              <SelectTrigger
                id="merge-target"
                className="h-10"
                data-testid="merge-target"
              >
                <SelectValue
                  placeholder={t("members.merge.targetPlaceholder")}
                />
              </SelectTrigger>
              <SelectContent>
                {targets.map((member) => (
                  <SelectItem key={member.id} value={member.id}>
                    {member.name} · {t(`members.role.${member.role}`)}
                    {member.user_id ? "" : ` · ${t("members.guest")}`}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <p className="text-xs leading-relaxed text-destructive">
            {t("members.merge.warning")}
          </p>
        </div>

        <DialogFooter className="gap-2">
          <Button
            type="button"
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={isSubmitting}
          >
            {t("members.merge.cancel")}
          </Button>
          <Button
            type="button"
            onClick={() => void handleMerge()}
            disabled={!canMerge}
            data-testid="merge-confirm"
          >
            {isSubmitting ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <GitMerge className="mr-2 h-4 w-4" />
            )}
            {t("members.merge.confirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
