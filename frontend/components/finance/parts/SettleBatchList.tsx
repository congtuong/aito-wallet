"use client";

import { ArrowRight, Wallet } from "lucide-react";
import {
  Card,
  CardContent,
} from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { formatVnd } from "@/lib/api";
import { statusLabel, statusTone } from "@/components/finance/helpers/finance-status";
import type { SettlementBatchResponse } from "@/components/members/types/settlement";
import type { Translate } from "./translate";

export type SettleBatchFilter = "active" | "done";

interface FilterChipProps {
  active: boolean;
  label: string;
  onClick: () => void;
}

function FilterChip({ active, label, onClick }: FilterChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-1 rounded-md text-xs font-medium transition-colors whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
        active
          ? "bg-card text-foreground shadow-sm"
          : "text-muted-foreground hover:text-foreground"
      }`}
    >
      {label}
    </button>
  );
}

interface SettleBatchListProps {
  t: Translate;
  batches: SettlementBatchResponse[];
  filter: SettleBatchFilter;
  activeCount: number;
  doneCount: number;
  /** Resolves a member id to a display name (already falls back to "unknown"). */
  resolveMemberName: (id: string) => string;
  onFilterChange: (filter: SettleBatchFilter) => void;
  onViewBatch: (batch: SettlementBatchResponse) => void;
}

export function SettleBatchList({
  t,
  batches,
  filter,
  activeCount,
  doneCount,
  resolveMemberName,
  onFilterChange,
  onViewBatch,
}: SettleBatchListProps) {
  const isActiveFilter = filter === "active";

  return (
    <div className="animate-batches rounded-xl border border-border bg-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 border-b border-border">
        <div className="flex items-center gap-2">
          <Wallet className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold tracking-tight">
            {t("settlement.tab.title")}
          </h3>
        </div>
        <div className="inline-flex items-center gap-1 p-1 rounded-lg border border-border bg-muted/40">
          <FilterChip
            active={isActiveFilter}
            label={t("settle.batches.active", { count: activeCount })}
            onClick={() => onFilterChange("active")}
          />
          <FilterChip
            active={!isActiveFilter}
            label={t("settle.batches.done", { count: doneCount })}
            onClick={() => onFilterChange("done")}
          />
        </div>
      </div>

      <div className="p-4 space-y-2">
        {batches.length === 0 ? (
          <EmptyState
            title={
              isActiveFilter
                ? t("settlement.tab.empty")
                : t("settle.batches.doneEmpty")
            }
            body={
              isActiveFilter
                ? t("settlement.tab.emptyBody")
                : t("settle.batches.doneEmptyBody")
            }
            icon={<Wallet className="h-7 w-7" />}
          />
        ) : (
          batches.map((batch) => {
            const tone = statusTone(batch.status, "batch");
            return (
              <Card
                key={batch.id}
                className="hover:border-primary/40 transition-colors rounded-xl border-border bg-card"
              >
                <CardContent className="p-3">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex min-w-0 flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
                      <div className="min-w-0">
                        <p className="text-xs text-muted-foreground leading-none mb-0.5">
                          {t("settlement.tab.from")}
                        </p>
                        <p className="font-medium truncate">
                          {batch.from_member_name ||
                            resolveMemberName(batch.from_member_id)}
                        </p>
                      </div>
                      <ArrowRight className="hidden h-4 w-4 shrink-0 text-muted-foreground sm:block" />
                      <div className="min-w-0">
                        <p className="text-xs text-muted-foreground leading-none mb-0.5">
                          {t("settlement.tab.to")}
                        </p>
                        <p className="font-medium truncate">
                          {batch.to_member_name ||
                            resolveMemberName(batch.to_member_id)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center justify-between gap-3 sm:shrink-0 sm:justify-end">
                      <div className="flex items-center gap-2 sm:flex-col sm:items-end sm:gap-0">
                        <Badge
                          variant="outline"
                          className={`shrink-0 text-[10px] px-1.5 py-0 min-h-4 rounded-sm ${tone}`}
                        >
                          {statusLabel(batch.status, "batch", t)}
                        </Badge>
                        <p className="font-semibold text-primary tabular-nums sm:mt-1">
                          {batch.status === "pending"
                            ? formatVnd(batch.remaining_amount)
                            : formatVnd(batch.paid_amount)}
                        </p>
                      </div>
                      <Button
                        className="h-9 shrink-0 rounded-lg"
                        onClick={() => onViewBatch(batch)}
                      >
                        {t("settlement.tab.viewBatch")}
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}
