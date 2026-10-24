"use client";

import { Loader2, Sparkles } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import type { Translate } from "./translate";

interface SettleTabHeaderProps {
  t: Translate;
  title: string;
  subtitle: string;
  /** True when the current member has at least one simplified debt. */
  hasDebts: boolean;
  /** True when a current tenant member was resolved for this tenant. */
  hasCurrentMember: boolean;
  /** Role of the current tenant member, when resolved. */
  role: string | undefined;
  isBulkCreating: boolean;
  onSettleMine: () => void;
  onSettleTenant: () => void;
}

export function SettleTabHeader({
  t,
  title,
  subtitle,
  hasDebts,
  hasCurrentMember,
  role,
  isBulkCreating,
  onSettleMine,
  onSettleTenant,
}: SettleTabHeaderProps) {
  const canSettleMine = hasDebts && hasCurrentMember;
  const canSettleTenant =
    hasDebts && (role === "admin" || role === "owner");

  return (
    <div className="animate-summary flex flex-col md:flex-row md:items-end md:justify-between gap-3">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">{title}</h2>
        <p className="text-sm text-muted-foreground">{subtitle}</p>
      </div>
      <div className="flex items-center gap-2 flex-wrap">
        {canSettleMine && (
          <Button
            variant="default"
            size="sm"
            className="rounded-md h-9"
            onClick={onSettleMine}
            disabled={isBulkCreating}
          >
            {isBulkCreating ? (
              <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="mr-2 h-3.5 w-3.5" />
            )}
            {t("settle.cta.settleAllMine")}
          </Button>
        )}
        {canSettleTenant && (
          <Button
            variant="outline"
            size="sm"
            className="rounded-md h-9"
            onClick={onSettleTenant}
            disabled={isBulkCreating}
          >
            {t("settle.cta.settleAllTenant")}
          </Button>
        )}
      </div>
    </div>
  );
}
