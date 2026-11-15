"use client";

import Link from "next/link";
import {
  PlusCircle,
  Send,
  Wallet,
  UserPlus,
  Settings,
  CalendarDays,
  QrCode,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { useQuickAction } from "@/components/parts/context/quick-action-context";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  tenantId: string;
  isAdmin: boolean;
}

// Quick actions: one filled primary action, then a clean neutral list.
// The row list keeps labels readable at any card width — the earlier
// two-column grid truncated every label to a single letter.
export function QuickActionsCard({ tenantId, isAdmin }: Props) {
  const { open: openQuickAction } = useQuickAction();
  const { t } = useLocale();

  return (
    <Card className="animate-section h-full rounded-2xl border border-border/70 bg-card">
      <CardHeader className="px-4 pb-2 pt-4">
        <CardTitle className="text-xs font-medium text-muted-foreground">
          {t("quickAction.title")}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-1.5 p-3 pt-1">
        <button
          onClick={() => openQuickAction("expense")}
          className="duo-press group flex w-full items-center gap-3 rounded-xl bg-primary px-3 py-2.5 text-left text-primary-foreground shadow-sm transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary-foreground/15">
            <PlusCircle className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">
              {t("dashboard.actions.splitExpense")}
            </p>
            <p className="truncate text-[11px] text-primary-foreground/75">
              {t("dashboard.actions.instantRecording")}
            </p>
          </div>
        </button>

        <ActionRow
          icon={QrCode}
          label={t("dashboard.myPosition.settleCta")}
          hint={t("dashboard.actions.settleHint")}
          href={`/t/${tenantId}/finance?tab=settle`}
        />

        {isAdmin && (
          <ActionRow
            icon={Wallet}
            label={t("dashboard.actions.recordTopup")}
            hint={t("dashboard.actions.paymentReceived")}
            onClick={() => openQuickAction("topup")}
          />
        )}

        {isAdmin && (
          <ActionRow
            icon={UserPlus}
            label={t("dashboard.actions.addMember")}
            hint={t("dashboard.actions.newMember")}
            onClick={() => openQuickAction("member")}
          />
        )}

        <ActionRow
          icon={CalendarDays}
          label={t("dashboard.actions.createEvent")}
          hint={t("dashboard.actions.collectRsvps")}
          href={`/t/${tenantId}/calendar`}
        />

        <ActionRow
          icon={Settings}
          label={t("dashboard.actions.settings")}
          hint={t("dashboard.actions.manageGroup")}
          href={`/t/${tenantId}/settings`}
        />
      </CardContent>
    </Card>
  );
}

function ActionRow({
  icon: Icon,
  label,
  hint,
  onClick,
  href,
}: {
  icon: typeof Send;
  label: string;
  hint: string;
  onClick?: () => void;
  href?: string;
}) {
  const inner = (
    <>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground transition-colors group-hover:text-primary">
        <Icon className="h-4 w-4" />
      </div>
      <div className="min-w-0">
        <p className="truncate text-sm font-medium text-foreground">{label}</p>
        <p className="truncate text-[11px] text-muted-foreground">{hint}</p>
      </div>
    </>
  );

  const className =
    "duo-press group flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition-colors hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background";

  if (href) {
    return (
      <Link href={href} className={className}>
        {inner}
      </Link>
    );
  }

  return (
    <button type="button" onClick={onClick} className={className}>
      {inner}
    </button>
  );
}
