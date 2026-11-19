"use client";

import { Pencil, Power, Repeat, Trash2 } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { formatVnd } from "@/lib/api";
import type { RecurringCashOutResponse } from "@/components/finance/types/recurring";
import type { Translate } from "./translate";

function getCronLabel(pattern: string, t: (key: string) => string): string {
  const labels: Record<string, string> = {
    "weekly:mon": t("recurring.cron.weeklyMon"),
    "weekly:tue": t("recurring.cron.weeklyTue"),
    "weekly:wed": t("recurring.cron.weeklyWed"),
    "weekly:thu": t("recurring.cron.weeklyThu"),
    "weekly:fri": t("recurring.cron.weeklyFri"),
    "weekly:sat": t("recurring.cron.weeklySat"),
    "weekly:sun": t("recurring.cron.weeklySun"),
    "monthly:1": t("recurring.cron.monthly1"),
    "monthly:15": t("recurring.cron.monthly15"),
  };
  return labels[pattern] || pattern;
}

interface RecurringTabItemCardProps {
  t: Translate;
  item: RecurringCashOutResponse;
  intlLocale: string;
  onEdit: (item: RecurringCashOutResponse) => void;
  onToggle: (id: string) => void;
  onDelete: (id: string) => void;
  /** A request for this item is already running. */
  isBusy?: boolean;
}

export function RecurringTabItemCard({
  t,
  item,
  intlLocale,
  onEdit,
  onToggle,
  onDelete,
  isBusy = false,
}: RecurringTabItemCardProps) {
  const cronLabel = getCronLabel(item.cron_pattern, t);

  return (
    <Card className="rounded-xl border-border bg-card overflow-hidden hover:border-primary/40 transition-colors">
      <CardContent className="p-0">
        <div className="flex items-center justify-between p-4 gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div
              className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${
                item.is_active
                  ? "bg-accent/10 text-accent"
                  : "bg-muted text-muted-foreground"
              }`}
            >
              <Repeat className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="font-medium truncate">{item.title}</p>
              <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                <Badge
                  variant="outline"
                  className="capitalize rounded-md text-[10px] px-1.5 py-0 min-h-4"
                >
                  {item.category}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  {cronLabel}
                </span>
              </div>
            </div>
          </div>
          <div className="text-right shrink-0 space-y-0.5">
            <p className="font-semibold tabular-nums">
              {formatVnd(item.total_amount)}
            </p>
            <Badge
              variant={item.is_active ? "default" : "secondary"}
              className="rounded-md text-[10px] px-1.5 py-0 min-h-4"
            >
              {item.is_active
                ? t("recurring.status.active")
                : t("recurring.status.paused")}
            </Badge>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-4 py-2">
          <p className="min-w-0 text-xs text-muted-foreground">
            {item.next_run
              ? t("recurring.nextRun", {
                  date: new Date(item.next_run).toLocaleDateString(intlLocale),
                })
              : t("recurring.noNextRun")}
          </p>
          <div className="ml-auto flex flex-wrap items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-xs rounded-md"
              onClick={() => onEdit(item)}
            >
              <Pencil className="h-3 w-3 mr-1" />
              {t("recurring.action.edit")}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-xs rounded-md"
              disabled={isBusy}
              onClick={() => onToggle(item.id)}
              title={
                item.is_active
                  ? t("recurring.action.pause")
                  : t("recurring.action.resume")
              }
            >
              <Power
                className={`h-3 w-3 mr-1 ${
                  item.is_active ? "text-signal-warning" : "text-accent"
                }`}
              />
              {item.is_active
                ? t("recurring.action.pause")
                : t("recurring.action.resume")}
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 rounded-md hover:text-destructive"
              onClick={() => onDelete(item.id)}
              title={t("recurring.action.delete")}
              aria-label={t("recurring.action.delete")}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
