"use client";

import {
  GitMerge,
  KeyRound,
  KeySquare,
  MoreVertical,
  Pencil,
  QrCode,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/members/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/parts/ui/dropdown-menu";
import { useMemberPinDialog } from "@/components/members/context/pin-dialog-context";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  member: MemberResponse;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onDelete: (memberId: string) => void;
  /** Admin-only merge action. Hidden when either prop is absent. */
  isAdmin?: boolean;
  onMerge?: (memberId: string) => void;
}

/**
 * The row's whole action set behind one compact kebab menu, so the row keeps
 * its width for the numbers that matter.
 *
 * The trigger and the portalled menu both stop propagation: the row itself
 * opens the member's detail panel on click, and a menu click is not a row
 * click.
 *
 * The PIN items are only triggers — the dialogs they open live above the
 * list (see `MemberPinDialogProvider`), so a menu closing or the row being
 * filtered away cannot take a half-typed PIN with it.
 */
export function MemberActionMenu({
  member,
  onEdit,
  onSettle,
  onDelete,
  isAdmin = false,
  onMerge,
}: Props) {
  const { t } = useLocale();
  const { openSetPin, openResetPin } = useMemberPinDialog();

  const itemClass = "gap-2 rounded-sm px-2 py-1.5 text-xs cursor-pointer";

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8 rounded-md hover:bg-muted"
          aria-label={t("members.action.more")}
          title={t("members.action.more")}
          data-testid={`member-actions-${member.id}`}
          onClick={(event) => event.stopPropagation()}
        >
          <MoreVertical className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="w-44 rounded-md origin-[var(--radix-dropdown-menu-content-transform-origin)]"
        onClick={(event) => event.stopPropagation()}
      >
        <DropdownMenuItem
          className={itemClass}
          data-testid={`set-pin-${member.id}`}
          onSelect={() => openSetPin({ id: member.id, name: member.name })}
        >
          <KeySquare className="h-3.5 w-3.5" />
          {t("members.setPin.button")}
        </DropdownMenuItem>
        <DropdownMenuItem
          className={itemClass}
          data-testid={`reset-pin-${member.id}`}
          onSelect={() => openResetPin({ id: member.id, name: member.name })}
        >
          <KeyRound className="h-3.5 w-3.5" />
          {t("members.resetPin.button")}
        </DropdownMenuItem>
        {member.remaining_debt > 0 ? (
          <DropdownMenuItem
            className={itemClass}
            onSelect={() => onSettle(member.id)}
          >
            <QrCode className="h-3.5 w-3.5" />
            {t("members.settleDebts")}
          </DropdownMenuItem>
        ) : null}
        <DropdownMenuItem
          className={itemClass}
          onSelect={() => onEdit(member.id)}
        >
          <Pencil className="h-3.5 w-3.5" />
          {t("members.action.edit")}
        </DropdownMenuItem>
        {isAdmin && onMerge ? (
          <DropdownMenuItem
            className={itemClass}
            data-testid={`merge-member-${member.id}`}
            onSelect={() => onMerge(member.id)}
          >
            <GitMerge className="h-3.5 w-3.5" />
            {t("members.merge.action")}
          </DropdownMenuItem>
        ) : null}
        <DropdownMenuSeparator />
        <DropdownMenuItem
          className={`${itemClass} text-destructive focus:bg-destructive/10 focus:text-destructive`}
          onSelect={() => onDelete(member.id)}
        >
          <Trash2 className="h-3.5 w-3.5" />
          {t("members.action.delete")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
