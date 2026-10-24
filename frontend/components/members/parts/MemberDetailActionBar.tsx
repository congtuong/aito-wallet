"use client";

import { Pencil, Trash2 } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { ResetPinButton } from "@/components/members/ResetPinButton";
import type { MemberResponse } from "@/components/members/types/member";

type Translate = (key: string) => string;

interface MemberDetailActionBarProps {
  t: Translate;
  tenantId: string;
  member: MemberResponse | null;
  onEdit?: (memberId: string) => void;
  onDelete?: (memberId: string) => void;
}

export function MemberDetailActionBar({
  t,
  tenantId,
  member,
  onEdit,
  onDelete,
}: MemberDetailActionBarProps) {
  if (!member || (!onEdit && !onDelete)) return null;

  return (
    <div
      className="border-t border-border bg-background/50 px-6 py-3 flex items-center justify-end gap-2"
      data-testid="member-detail-panel-actions"
    >
      {onEdit ? (
        <Button
          variant="ghost"
          size="sm"
          className="rounded-md"
          onClick={() => onEdit(member.id)}
          data-testid="member-detail-panel-edit"
        >
          <Pencil className="mr-1.5 h-3.5 w-3.5" />
          {t("members.action.edit")}
        </Button>
      ) : null}
      <ResetPinButton
        tenantId={tenantId}
        memberId={member.id}
        memberName={member.name}
      />
      {onDelete ? (
        <Button
          variant="ghost"
          size="sm"
          className="rounded-md hover:text-destructive"
          onClick={() => onDelete(member.id)}
          data-testid="member-detail-panel-delete"
        >
          <Trash2 className="mr-1.5 h-3.5 w-3.5" />
          {t("members.action.delete")}
        </Button>
      ) : null}
    </div>
  );
}
