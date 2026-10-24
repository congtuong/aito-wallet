"use client";

import { Receipt } from "lucide-react";
import {
  SidePanelHeader,
  SidePanelTitle,
  SidePanelDescription,
} from "@/components/members/ui/side-panel";
import { DebtSummaryTiles } from "./DebtSummaryTiles";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface DebtSummaryHeaderProps {
  t: Translate;
  memberName?: string;
  totalOwed: number;
  totalOwedBy: number;
  net: number;
  showSummary: boolean;
}

export function DebtSummaryHeader({
  t,
  memberName,
  totalOwed,
  totalOwedBy,
  net,
  showSummary,
}: DebtSummaryHeaderProps) {
  return (
    <SidePanelHeader className="p-6">
      <SidePanelTitle className="text-xl font-semibold flex items-center gap-2">
        <Receipt className="h-5 w-5 text-primary" />
        {t("debts.panelTitle") || "Debt pairs"}
        {memberName && (
          <span className="text-muted-foreground font-normal">
            · {memberName}
          </span>
        )}
      </SidePanelTitle>
      <SidePanelDescription>
        {t("debts.panelSubtitle") ||
          "All outstanding debt pairs involving this member, broken out by counterparty."}
      </SidePanelDescription>
      {showSummary && (
        <DebtSummaryTiles
          t={t}
          totalOwed={totalOwed}
          totalOwedBy={totalOwedBy}
          net={net}
        />
      )}
    </SidePanelHeader>
  );
}
