"use client";

import { KeyRound } from "lucide-react";

import { useMemberPinDialog } from "@/components/members/context/pin-dialog-context";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";

interface Props {
  tenantId: string;
  memberId: string;
  memberName: string;
}

/**
 * Admin-only: generate a fresh PIN for a member row.
 *
 * The backend handles role enforcement (403 if caller isn't admin),
 * so this button can be rendered for any member — the server is the
 * source of truth for authorization.
 *
 * The button is only a trigger. The dialog it opens lives above the
 * member list, so it survives the list changing under it — a search that
 * filters the row away used to take the open dialog with it.
 */
export function ResetPinButton({ memberId, memberName }: Props) {
  const { t } = useLocale();
  const { openResetPin } = useMemberPinDialog();

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className="rounded-md hover:bg-muted h-8 w-8"
      onClick={() => openResetPin({ id: memberId, name: memberName })}
      data-testid={`reset-pin-${memberId}`}
      title={t("members.resetPin.button")}
      aria-label={t("members.resetPin.button")}
    >
      <KeyRound className="h-4 w-4" />
    </Button>
  );
}
