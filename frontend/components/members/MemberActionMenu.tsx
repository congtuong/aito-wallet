"use client";

import { QrCode, Pencil, Trash2 } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { ResetPinButton } from "@/components/members/ResetPinButton";
import { CopyMemberPinLinkButton } from "@/components/members/CopyMemberPinLinkButton";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  member: MemberResponse;
  tenantId: string;
  onEdit: (memberId: string) => void;
  onSettle: (memberId: string) => void;
  onDelete: (memberId: string) => void;
  /**
   * Layout variant. ``table`` matches the desktop table cells (right-aligned,
   * 8px square, hover:bg-muted). ``card`` matches the mobile card footer
   * (slightly different spacing and hover color).
   */
  variant?: "table" | "card";
}

/**
 * The cluster of icon-only action buttons that appears at the end of every
 * member row — used by both the desktop table and the mobile card so we
 * don't repeat the markup in two places.
 *
 * Each button stops propagation on the row so clicking an action doesn't
 * also trigger the row's onClick (which would open the detail panel).
 */
export function MemberActionMenu({
  member,
  tenantId,
  onEdit,
  onSettle,
  onDelete,
  variant = "table",
}: Props) {
  const { t } = useLocale();
  const btnClass =
    variant === "card"
      ? "h-8 w-8 rounded-md hover:bg-muted"
      : "rounded-md hover:bg-muted h-8 w-8";

  const handleRow = (
    event: React.MouseEvent<HTMLButtonElement>,
    fn: () => void,
  ) => {
    // Stop the parent row's onClick from also firing.
    event.stopPropagation();
    fn();
  };

  return (
    <div className="flex gap-1" onClick={(e) => e.stopPropagation()}>
      <ResetPinButton
        tenantId={tenantId}
        memberId={member.id}
        memberName={member.name}
      />
      <CopyMemberPinLinkButton
        tenantId={tenantId}
        memberId={member.id}
        className={btnClass}
      />
      {member.remaining_debt > 0 ? (
        <Button
          variant="ghost"
          size="icon"
          className={btnClass}
          title={t("members.settleDebts")}
          aria-label={t("members.settleDebts")}
          onClick={(e) => handleRow(e, () => onSettle(member.id))}
        >
          <QrCode className="h-4 w-4" />
        </Button>
      ) : null}
      <Button
        variant="ghost"
        size="icon"
        className={btnClass}
        onClick={(e) => handleRow(e, () => onEdit(member.id))}
        title={t("members.action.edit")}
        aria-label={t("members.action.edit")}
      >
        <Pencil className="h-4 w-4" />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className={`${btnClass} hover:text-destructive`}
        onClick={(e) => handleRow(e, () => onDelete(member.id))}
        title={t("members.action.delete")}
        aria-label={t("members.action.delete")}
      >
        <Trash2 className="h-4 w-4" />
      </Button>
    </div>
  );
}
