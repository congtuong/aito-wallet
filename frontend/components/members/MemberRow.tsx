"use client";

import {
  QrCode,
  Pencil,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/members/ui/button";
import {
  TableCell,
  TableRow,
} from "@/components/members/ui/table";
import { Badge } from "@/components/members/ui/badge";
import { BalanceBadge } from "@/components/BalanceBadge";
import { GuestBadge, PinLoginIndicator } from "@/components/members/GuestBadge";
import { ResetPinButton } from "@/components/members/ResetPinButton";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  member: MemberResponse;
  tenantId: string;
  onClick: (memberId: string, memberName: string) => void;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onDelete: (memberId: string) => void;
}

// One member row inside the members table. Renders name + role + balance +
// action buttons.
export function MemberRow({
  member,
  tenantId,
  onClick,
  onEdit,
  onSettle,
  onDelete,
}: Props) {
  const { t } = useLocale();

  return (
    <TableRow
      className="hover:bg-muted/40 transition-colors border-border/40 cursor-pointer"
      onClick={(e) => {
        if ((e.target as HTMLElement).closest("button")) return;
        onClick(member.id, member.name);
      }}
    >
      <TableCell className="px-6 py-3 font-medium">
        <div className="flex items-center gap-2">
          <span>{member.name}</span>
          {member.user_id == null && <GuestBadge />}
          {member.pin_hash != null && member.user_id != null && (
            <PinLoginIndicator />
          )}
        </div>
      </TableCell>
      <TableCell className="px-6 py-3 text-muted-foreground">
        {member.phone || (
          <span className="text-xs font-medium text-signal-warning">
            {t("members.noPhone")}
          </span>
        )}
      </TableCell>
      <TableCell className="px-6 py-3">
        <Badge
          variant="outline"
          className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
        >
          {member.role}
        </Badge>
      </TableCell>
      <TableCell className="px-6 py-3 text-right">
        <BalanceBadge
          balance={member.balance}
          remainingDebt={member.remaining_debt}
          credit={member.credit}
        />
      </TableCell>
      <TableCell className="px-6 py-3 text-right">
        <div className="flex justify-end gap-1">
          <ResetPinButton
            tenantId={tenantId}
            memberId={member.id}
            memberName={member.name}
          />
          {member.remaining_debt > 0 && (
            <Button
              variant="ghost"
              size="icon"
              className="rounded-md hover:bg-muted h-8 w-8"
              title={t("members.settleDebts")}
              aria-label={t("members.settleDebts")}
              onClick={() => onSettle(member.id)}
            >
              <QrCode className="h-4 w-4" />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon"
            className="rounded-md hover:bg-muted h-8 w-8"
            title={t("members.action.edit")}
            aria-label={t("members.action.edit")}
            onClick={() => onEdit(member.id)}
          >
            <Pencil className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="rounded-md hover:bg-muted h-8 w-8 hover:text-destructive"
            title={t("members.action.delete")}
            aria-label={t("members.action.delete")}
            onClick={() => onDelete(member.id)}
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </TableCell>
    </TableRow>
  );
}
