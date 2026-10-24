"use client";

import { RestoreMemberDialog } from "../RestoreMemberDialog";
import type { MemberResponse } from "@/components/members/types/member";

interface ArchiveRestoreDialogProps {
  tenantId: string;
  restoreTarget: MemberResponse | null;
  onRestored: (memberId: string) => void;
  onDismiss: () => void;
}

export function ArchiveRestoreDialog({
  tenantId,
  restoreTarget,
  onRestored,
  onDismiss,
}: ArchiveRestoreDialogProps) {
  if (!restoreTarget) return null;

  return (
    <RestoreMemberDialog
      tenantId={tenantId}
      memberId={restoreTarget.id}
      memberName={restoreTarget.name}
      open={restoreTarget !== null}
      onOpenChange={(o) => !o && onDismiss()}
      onRestored={() => onRestored(restoreTarget.id)}
    />
  );
}
