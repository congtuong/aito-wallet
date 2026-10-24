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
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { useQuickAction } from "@/components/parts/context/quick-action-context";
import { useLocale } from "@/components/members/context/locale-context";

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
    <Card className="animate-section rounded-xl border border-border bg-card lg:col-span-2 @container">
      {/* The columns follow the card's own width, not the viewport's: the card
          sits in a grid column, so a viewport breakpoint would pack four
          columns into a space that holds two and truncate every label. */}
      <CardContent className="p-4 grid grid-cols-1 @lg:grid-cols-2 @3xl:grid-cols-3 @6xl:grid-cols-4 gap-2">
        <button
          onClick={() => openQuickAction("expense")}
          className="group flex items-center gap-3 rounded-lg border border-primary/20 bg-primary/5 hover:bg-primary/10 transition-colors px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          <div className="h-8 w-8 rounded-md bg-primary/15 flex items-center justify-center text-primary shrink-0">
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
          className="group flex items-center gap-3 rounded-lg border border-primary/20 bg-primary/5 hover:bg-primary/10 transition-colors px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          <div className="h-8 w-8 rounded-md bg-primary/15 flex items-center justify-center text-primary shrink-0">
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
            className="group flex items-center gap-3 rounded-lg border border-accent/20 bg-accent/5 hover:bg-accent/10 transition-colors px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
          >
            <div className="h-8 w-8 rounded-md bg-accent/15 flex items-center justify-center text-accent shrink-0">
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
            className="group flex items-center gap-3 rounded-lg border border-accent/20 bg-accent/5 hover:bg-accent/10 transition-colors px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
          >
            <div className="h-8 w-8 rounded-md bg-accent/15 flex items-center justify-center text-accent shrink-0">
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
          className="group flex items-center gap-3 rounded-lg border border-destructive/20 bg-destructive/5 hover:bg-destructive/10 transition-colors px-3 py-2.5 text-left"
        >
          <div className="h-8 w-8 rounded-md bg-destructive/15 flex items-center justify-center text-destructive shrink-0">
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
          <div className="h-8 w-8 rounded-md bg-muted flex items-center justify-center text-muted-foreground shrink-0">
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
