"use client";

import Link from "next/link";
import {
  PlusCircle,
  Send,
  Wallet,
  UserPlus,
  Settings,
  CalendarDays,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { useQuickAction } from "@/lib/quick-action-context";
import { useLocale } from "@/lib/locale-context";

interface Props {
  tenantId: string;
  isAdmin: boolean;
}

// Dashboard quick actions grid: split expense, send P2P, topup, add member, settings.
// Hidden buttons gated by `isAdmin`. motion-craft §8: card visible by default; gsap
// fromTo handled by parent (uses .animate-section selector).
export function QuickActionsCard({ tenantId, isAdmin }: Props) {
  const { open: openQuickAction } = useQuickAction();
  const { t } = useLocale();

  return (
    <Card className="animate-section rounded-xl border border-border bg-card lg:col-span-2">
      <CardContent className="p-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
        <button
          onClick={() => openQuickAction("expense")}
          className="group flex items-center gap-3 rounded-lg border border-border bg-primary/5 hover:bg-primary/10 transition-colors px-3 py-2.5 text-left"
        >
          <div className="h-8 w-8 rounded-md bg-primary/10 flex items-center justify-center text-primary shrink-0">
            <PlusCircle className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium truncate">
              {t("dashboard.actions.splitExpense")}
            </p>
            <p className="text-xs text-muted-foreground truncate">
              {t("dashboard.actions.instantRecording")}
            </p>
          </div>
        </button>

        <button
          onClick={() => openQuickAction("transfer")}
          className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
        >
          <div className="h-8 w-8 rounded-md bg-sky-500/10 flex items-center justify-center text-sky-600 shrink-0">
            <Send className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium truncate">
              {t("dashboard.actions.sendP2P")}
            </p>
            <p className="text-xs text-muted-foreground truncate">
              {t("dashboard.actions.directTransfer")}
            </p>
          </div>
        </button>

        {isAdmin && (
          <button
            onClick={() => openQuickAction("topup")}
            className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
          >
            <div className="h-8 w-8 rounded-md bg-emerald-500/10 flex items-center justify-center text-emerald-600 shrink-0">
              <Wallet className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium truncate">
                {t("dashboard.actions.recordTopup")}
              </p>
              <p className="text-xs text-muted-foreground truncate">
                {t("dashboard.actions.paymentReceived")}
              </p>
            </div>
          </button>
        )}

        {isAdmin && (
          <button
            onClick={() => openQuickAction("member")}
            className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
          >
            <div className="h-8 w-8 rounded-md bg-blue-500/10 flex items-center justify-center text-blue-600 shrink-0">
              <UserPlus className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium truncate">
                {t("dashboard.actions.addMember")}
              </p>
              <p className="text-xs text-muted-foreground truncate">
                {t("dashboard.actions.newMember")}
              </p>
            </div>
          </button>
        )}

        <Link
          href={`/t/${tenantId}/calendar`}
          className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
        >
          <div className="h-8 w-8 rounded-md bg-violet-500/10 flex items-center justify-center text-violet-600 shrink-0">
            <CalendarDays className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium truncate">
              {t("dashboard.actions.createEvent")}
            </p>
            <p className="text-xs text-muted-foreground truncate">
              {t("dashboard.actions.collectRsvps")}
            </p>
          </div>
        </Link>

        <Link
          href={`/t/${tenantId}/settings`}
          className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
        >
          <div className="h-8 w-8 rounded-md bg-amber-500/10 flex items-center justify-center text-amber-600 shrink-0">
            <Settings className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium truncate">
              {t("dashboard.actions.settings")}
            </p>
            <p className="text-xs text-muted-foreground truncate">
              {t("dashboard.actions.manageGroup")}
            </p>
          </div>
        </Link>
      </CardContent>
    </Card>
  );
}
