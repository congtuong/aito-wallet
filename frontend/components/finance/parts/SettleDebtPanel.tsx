"use client";

import { QrCode, User } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { EmptyState } from "@/components/members/ui/empty-state";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";

export interface SettleDebtPanelItem {
  key: string;
  name: string;
  meta: string;
  amount: number;
  primaryLabel: string;
  onPrimary: () => void;
}

interface SettleDebtPanelProps {
  title: string;
  subtitle: string;
  tone: "destructive" | "emerald";
  total: number;
  items: SettleDebtPanelItem[];
  emptyTitle: string;
  emptyBody: string;
}

export function SettleDebtPanel({
  title,
  subtitle,
  tone,
  total,
  items,
  emptyTitle,
  emptyBody,
}: SettleDebtPanelProps) {
  const { t } = useLocale();
  const empty = items.length === 0;
  const toneClasses = {
    destructive: {
      icon: "bg-destructive/10 text-destructive",
      amount: "text-destructive",
    },
    emerald: {
      icon: "bg-accent/10 text-accent",
      amount: "text-accent",
    },
  }[tone];

  return (
    <Card className="animate-panel rounded-xl border border-border bg-card overflow-hidden">
      <CardHeader className="pb-3 border-b border-border bg-muted/30">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <CardTitle className="text-sm font-semibold tracking-tight">
              {title}
            </CardTitle>
            <CardDescription className="text-xs text-muted-foreground mt-0.5">
              {subtitle}
            </CardDescription>
          </div>
          <div className="text-right shrink-0">
            <p
              className={`text-2xl font-semibold tabular-nums ${toneClasses.amount}`}
            >
              {empty ? "—" : formatVnd(total)}
            </p>
 <p className="text-xs font-medium text-muted-foreground">
              {items.length}{" "}
              {t(
                items.length === 1
                  ? "debts.settleAll.entryOne"
                  : "debts.settleAll.entries",
              )}
            </p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="p-3 space-y-2 max-h-[40vh] overflow-y-auto custom-scrollbar">
        {empty ? (
          <EmptyState
            title={emptyTitle}
            body={emptyBody}
            icon={<User className="h-7 w-7" />}
          />
        ) : (
          items.map((it) => (
            <div
              key={it.key}
              className="flex flex-col gap-3 rounded-lg border border-border bg-card p-3 transition-colors hover:border-primary/40 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${toneClasses.icon}`}
                >
                  <User className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="font-medium truncate">{it.name}</p>
                  <p className="text-xs text-muted-foreground">{it.meta}</p>
                </div>
              </div>
              <div className="flex items-center justify-between gap-3 sm:shrink-0 sm:justify-end">
                <p
                  className={`font-semibold tabular-nums ${toneClasses.amount}`}
                >
                  {formatVnd(it.amount)}
                </p>
                <Button
                  size="sm"
                  className="h-8 rounded-md"
                  onClick={it.onPrimary}
                >
                  <QrCode className="mr-1 h-3.5 w-3.5" />
                  {it.primaryLabel}
                </Button>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}
