"use client";

import { Loader2 } from "lucide-react";
import type { AllPairsResponse, DebtPair } from "@/components/members/types/settlement";
import { DebtPairSection } from "./DebtPairSection";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface DebtPanelContentProps {
  t: Translate;
  loading: boolean;
  error: string | null;
  data: AllPairsResponse | null;
  onSettle: (pair: DebtPair) => void;
  onSettleAll: () => void;
}

export function DebtPanelContent({
  t,
  loading,
  error,
  data,
  onSettle,
  onSettleAll,
}: DebtPanelContentProps) {
  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        <p className="text-sm text-muted-foreground">
          {t("common.loading") || "Loading..."}
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-10 text-sm text-destructive">{error}</div>
    );
  }

  if (!data) return null;

  return (
    <>
      <DebtPairSection
        title={t("debts.iOwe") || "I owe"}
        emptyText={t("debts.iOweEmpty") || "No outstanding debts."}
        pairs={data.owed}
        direction="owe"
        onSettle={onSettle}
        onSettleAll={data.owed.length > 1 ? onSettleAll : undefined}
      />
      <DebtPairSection
        title={t("debts.owedToMe") || "Owed to me"}
        emptyText={t("debts.owedToMeEmpty") || "No one owes this member."}
        pairs={data.owed_by}
        direction="owed"
        onSettle={undefined}
        onSettleAll={undefined}
      />
    </>
  );
}
