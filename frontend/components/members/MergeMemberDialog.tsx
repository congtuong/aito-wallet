"use client";

import { useEffect, useState } from "react";
import { Check, ChevronRight, ChevronLeft, GitMerge, Loader2 } from "lucide-react";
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
import { MergePreviewCard } from "./MergePreviewCard";
import type { MemberResponse, MergePreview, MergeResult } from "@/lib/types";

interface Props {
  tenantId: string;
  /** The two members the admin selected — order is informational only. */
  survivor: MemberResponse;
  absorbed: MemberResponse;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Fires with the audit_id after a successful merge. Parent shows the
   *  undo toast because undo requires its own API call + state. */
  onMerged: (result: MergeResult) => void;
}

type Step = 1 | 2 | 3;

// 3-step merge wizard: pick survivor → preview impact → confirm. Step 1 is
// required because the merge preview depends on knowing which side survives.
// State resets every time the dialog reopens so old preview data can't leak
// across different member pairs.
export function MergeMemberDialog({
  tenantId,
  survivor,
  absorbed,
  open,
  onOpenChange,
  onMerged,
}: Props) {
  const { t } = useLocale();
  const [step, setStep] = useState<Step>(1);
  const [chosenSurvivorId, setChosenSurvivorId] = useState<string | null>(
    null,
  );
  const [preview, setPreview] = useState<MergePreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Reset state whenever the dialog reopens so a stale survivor choice from
  // a previous pair can't be carried over.
  useEffect(() => {
    if (open) {
      setStep(1);
      setChosenSurvivorId(null);
      setPreview(null);
      setPreviewLoading(false);
      setSubmitting(false);
    }
  }, [open, survivor.id, absorbed.id]);

  const chosenSurvivor =
    chosenSurvivorId === survivor.id ? survivor : absorbed;
  const chosenAbsorbed =
    chosenSurvivorId === survivor.id ? absorbed : survivor;

  const goNext = async () => {
    if (!chosenSurvivorId) return;
    if (step === 1) {
      setStep(2);
      setPreview(null);
      setPreviewLoading(true);
      try {
        const result = await memberApi.mergePreview(
          tenantId,
          chosenSurvivor.id,
          chosenAbsorbed.id,
        );
        setPreview(result);
      } catch (err: unknown) {
        const message =
          (err as { message?: string })?.message ||
          t("members.merge.previewFailed") ||
          "Failed to preview merge";
        toast.error(message);
        // Fall back to step 1 so the admin can pick a different survivor or
        // close the dialog.
        setStep(1);
      } finally {
        setPreviewLoading(false);
      }
    } else if (step === 2) {
      setStep(3);
    }
  };

  const goBack = () => {
    if (step === 2) setStep(1);
    else if (step === 3) setStep(2);
  };

  const handleMerge = async () => {
    if (!chosenSurvivorId) return;
    setSubmitting(true);
    try {
      const result = await memberApi.merge(
        tenantId,
        chosenSurvivor.id,
        chosenAbsorbed.id,
      );
      toast.success(t("members.merge.merged") || "Members merged");
      onMerged(result);
      onOpenChange(false);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message ||
        t("members.merge.mergeFailed") ||
        "Merge failed";
      toast.error(message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg rounded-xl border-border">
        <DialogHeader>
          <DialogTitle className="text-base font-semibold flex items-center gap-2">
            <GitMerge className="h-4 w-4 text-primary" />
            {t("members.merge.title") || "Merge members"}
          </DialogTitle>
          <DialogDescription>
            {step === 1
              ? t("members.merge.pickSurvivor") ||
                "Pick the survivor — the other member is absorbed."
              : step === 2
                ? t("members.merge.preview") || "Preview"
                : t("members.merge.confirm") || "Merge"}
          </DialogDescription>
        </DialogHeader>

        {/* Step indicator: dots + labels so admins know where they are. */}
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span
            className={
              step >= 1 ? "text-primary font-medium" : "text-muted-foreground"
            }
          >
            1. {t("members.merge.pickSurvivor") || "Pick"}
          </span>
          <ChevronRight className="h-3 w-3" />
          <span
            className={
              step >= 2 ? "text-primary font-medium" : "text-muted-foreground"
            }
          >
            2. {t("members.merge.preview") || "Preview"}
          </span>
          <ChevronRight className="h-3 w-3" />
          <span
            className={
              step >= 3 ? "text-primary font-medium" : "text-muted-foreground"
            }
          >
            3. {t("members.merge.confirm") || "Confirm"}
          </span>
        </div>

        {step === 1 && (
          <div className="space-y-3">
            <p className="text-sm text-muted-foreground">
              {t("members.merge.survivorHelp") ||
                "The survivor keeps its identity; the absorbed is archived and its transactions reassigned."}
            </p>
            <div className="space-y-2">
              <SurvivorRow
                member={survivor}
                label={t("members.merge.keep") || "Keep"}
                checked={chosenSurvivorId === survivor.id}
                onChange={() => setChosenSurvivorId(survivor.id)}
              />
              <SurvivorRow
                member={absorbed}
                label={t("members.merge.absorbInto") || "Absorb into"}
                checked={chosenSurvivorId === absorbed.id}
                onChange={() => setChosenSurvivorId(absorbed.id)}
              />
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-3">
            {previewLoading ? (
              <div className="flex flex-col items-center justify-center py-8 space-y-2">
                <Loader2 className="h-6 w-6 animate-spin text-primary" />
                <p className="text-sm text-muted-foreground">
                  {t("members.merge.previewLoading") || "Calculating impact…"}
                </p>
              </div>
            ) : preview ? (
              <MergePreviewCard preview={preview} />
            ) : null}
          </div>
        )}

        {step === 3 && preview && chosenAbsorbed && (
          <div className="rounded-md border border-border bg-muted/30 p-3 text-sm space-y-1">
            <p>
              <span className="font-medium">{chosenAbsorbed.name}</span>{" "}
              {t("members.merge.absorbedInto") || "absorbed into"}{" "}
              <span className="font-medium">{chosenSurvivor.name}</span>.
            </p>
            <p className="text-muted-foreground">
              {t("members.merge.confirmHelp") ||
                "This action can be undone within 24 hours."}
            </p>
          </div>
        )}

        <DialogFooter className="gap-2">
          <Button
            variant="outline"
            className="h-9 rounded-md"
            onClick={() => onOpenChange(false)}
            disabled={submitting}
          >
            {t("members.merge.cancel") || "Cancel"}
          </Button>

          {step > 1 && (
            <Button
              variant="outline"
              className="h-9 rounded-md"
              onClick={goBack}
              disabled={submitting}
            >
              <ChevronLeft className="mr-1 h-4 w-4" />
              {t("members.merge.back") || "Back"}
            </Button>
          )}

          {step === 1 && (
            <Button
              className="h-9 rounded-md"
              onClick={goNext}
              disabled={!chosenSurvivorId}
            >
              {t("members.merge.next") || "Next"}
              <ChevronRight className="ml-1 h-4 w-4" />
            </Button>
          )}

          {step === 2 && (
            <Button
              className="h-9 rounded-md"
              onClick={goNext}
              disabled={!preview || submitting}
            >
              {t("members.merge.next") || "Next"}
              <ChevronRight className="ml-1 h-4 w-4" />
            </Button>
          )}

          {step === 3 && (
            <Button
              className="h-9 rounded-md"
              onClick={handleMerge}
              disabled={submitting}
            >
              {submitting && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {t("members.merge.confirm") || "Merge"}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

interface SurvivorRowProps {
  member: MemberResponse;
  label: string;
  checked: boolean;
  onChange: () => void;
}

function SurvivorRow({ member, label, checked, onChange }: SurvivorRowProps) {
  return (
    <label
      className={`flex items-center gap-3 rounded-lg border px-3 py-2 cursor-pointer transition-colors ${
        checked
          ? "border-primary bg-primary/5"
          : "border-border hover:bg-muted/40"
      }`}
    >
      <input
        type="radio"
        name="merge-survivor"
        checked={checked}
        onChange={onChange}
        className="h-4 w-4 text-primary accent-primary"
      />
      <div className="flex-1 min-w-0">
        <p className="font-medium truncate">{member.name}</p>
        <p className="text-xs text-muted-foreground">
          {label}
          {member.phone ? ` · ${member.phone}` : ""}
        </p>
      </div>
      {checked && <Check className="h-4 w-4 text-primary" />}
    </label>
  );
}