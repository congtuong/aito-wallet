"use client";

import {
  QrCode,
  Lock as LockIcon,
  Pencil,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  TableCell,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { BalanceBadge } from "@/components/BalanceBadge";
import { GhostBadge } from "./GhostBadge";
import { LinkedUserPill } from "./LinkedUserPill";
import { useLocale } from "@/lib/locale-context";
import type { MemberResponse } from "@/lib/types";

interface Props {
  member: MemberResponse;
  onClick: (memberId: string, memberName: string) => void;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onResetPin: (memberId: string, memberName: string) => void;
  onDelete: (memberId: string) => void;
}

// One member row inside the members table. Renders name + role + balance +
// action buttons, plus the ghost badge when user_id is null and the
// linked-user pill when linked_user is populated. Both can show together
// when a member is mid-link (data drift) so admins see the inconsistency.
export function MemberRow({
  member,
  onClick,
  onEdit,
  onSettle,
  onResetPin,
  onDelete,
}: Props) {
  const { t } = useLocale();
  const isGhost = member.user_id === null || member.user_id === undefined;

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
          {isGhost && <GhostBadge />}
          {member.linked_user && <LinkedUserPill user={member.linked_user} />}
        </div>
      </TableCell>
      <TableCell className="px-6 py-3 text-muted-foreground">
        {member.phone || "-"}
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
          {member.remaining_debt > 0 && (
            <Button
              variant="ghost"
              size="icon"
              className="rounded-md hover:bg-muted h-8 w-8"
              title={t("members.settleDebts")}
              onClick={() => onSettle(member.id)}
            >
              <QrCode className="h-4 w-4" />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon"
            className="rounded-md hover:bg-muted h-8 w-8"
            title={t("members.pin.resetTitle")}
            onClick={() => onResetPin(member.id, member.name)}
          >
            <LockIcon className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="rounded-md hover:bg-muted h-8 w-8"
            onClick={() => onEdit(member.id)}
          >
            <Pencil className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="rounded-md hover:bg-muted h-8 w-8 hover:text-destructive"
            onClick={() => onDelete(member.id)}
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </TableCell>
    </TableRow>
  );
}