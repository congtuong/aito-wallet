"use client";

import {
  DialogDescription,
  DialogHeader,
  DialogTitle
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import { ChevronLeft } from "lucide-react";
import type { ActionType } from "@/components/parts/context/quick-action-context";

interface QuickActionHeaderProps {
  activeAction: ActionType;
  t: (key: string) => string;
  onBack: () => void;
}

export function QuickActionHeader({
  activeAction,
  t,
  onBack
}: QuickActionHeaderProps) {
  return (
    <DialogHeader className="mb-8">
      <div className="flex items-center justify-between">
        <div className="w-12">
          {activeAction !== "none" && (
            <Button
              variant="ghost"
              size="sm"
              onClick={onBack}
              className="rounded-2xl h-12 w-12 p-0 bg-background/50 hover:bg-background border border-primary/5 hover:border-primary/20 transition-colors dark:bg-card/50 dark:hover:bg-card"
              aria-label="Go back"
              title="Go back"
            >
              <ChevronLeft className="h-6 w-6" aria-hidden="true" />
            </Button>
          )}
        </div>
        <div className="flex-1 text-center">
          <DialogTitle className="text-2xl md:text-3xl font-heading font-black tracking-tight bg-gradient-to-br from-foreground to-muted-foreground dark:from-foreground dark:to-muted-foreground bg-clip-text text-transparent">
            {activeAction === "none" && t("quickAction.title")}
            {activeAction === "expense" && t("quickAction.expense.title")}
            {activeAction === "member" && t("quickAction.member.title")}
            {activeAction === "topup" && t("quickAction.topup.title")}
            {activeAction === "transfer" && t("quickAction.transfer.title")}
          </DialogTitle>
          <DialogDescription className="font-bold text-xs md:text-sm text-muted-foreground dark:text-muted-foreground mt-1">
            {activeAction === "none" && t("quickAction.desc")}
            {activeAction === "expense" && t("quickAction.expense.desc")}
            {activeAction === "member" && t("quickAction.member.desc")}
            {activeAction === "topup" && t("quickAction.topup.desc")}
            {activeAction === "transfer" && t("quickAction.transfer.desc")}
          </DialogDescription>
        </div>
        <div className="w-12" />
      </div>
    </DialogHeader>
  );
}
