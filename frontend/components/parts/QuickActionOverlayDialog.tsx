"use client";

import type { RefObject } from "react";
import {
  Dialog,
  DialogContent
} from "@/components/finance/ui/dialog";
import { cn } from "@/components/parts/helpers/utils";
import type { ActionType } from "@/components/parts/context/quick-action-context";
import type { MemberIdentity, MemberResponse } from "@/components/members/types/member";
import { QuickActionHeader } from "@/components/parts/QuickActionHeader";
import { QuickActionCardGrid } from "@/components/parts/QuickActionCardGrid";
import { QuickActionFormPanel } from "@/components/parts/QuickActionFormPanel";

interface QuickActionOverlayDialogProps {
  isOpen: boolean;
  activeAction: ActionType;
  isAdmin: boolean;
  tenantId?: string;
  members: MemberResponse[];
  currentMember: MemberIdentity | null;
  isMembersLoading: boolean;
  t: (key: string) => string;
  contentWrapperRef: RefObject<HTMLDivElement | null>;
  formsRef: RefObject<HTMLDivElement | null>;
  onSelect: (type: ActionType) => void;
  onBack: () => void;
  onSuccess: () => void;
  onClose: () => void;
}

export function QuickActionOverlayDialog({
  isOpen,
  activeAction,
  isAdmin,
  tenantId,
  members,
  currentMember,
  isMembersLoading,
  t,
  contentWrapperRef,
  formsRef,
  onSelect,
  onBack,
  onSuccess,
  onClose
}: QuickActionOverlayDialogProps) {
  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        className={cn(
          "rounded-[3rem] border-none shadow-2xl p-0 overflow-hidden bg-background/95 backdrop-blur-2xl transition-[opacity,transform] duration-500 ease-in-out dark:bg-card/95",
          activeAction === "none" ? "max-w-2xl" : "max-w-4xl"
        )}
      >
        <div className="p-8 md:p-10">
          <QuickActionHeader activeAction={activeAction} t={t} onBack={onBack} />

          <div ref={contentWrapperRef} className="relative overflow-hidden">
            {activeAction === "none" && (
              <QuickActionCardGrid isAdmin={isAdmin} t={t} onSelect={onSelect} />
            )}

            {activeAction !== "none" && (
              <QuickActionFormPanel
                activeAction={activeAction}
                tenantId={tenantId}
                members={members}
                currentMember={currentMember}
                isMembersLoading={isMembersLoading}
                t={t}
                formsRef={formsRef}
                onSuccess={onSuccess}
                onCancel={onBack}
              />
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
