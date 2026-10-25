"use client";

import { KeySquare } from "lucide-react";

import { useMemberPinDialog } from "@/components/members/context/pin-dialog-context";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";

interface Props {
  tenantId: string;
  memberId: string;
  memberName: string;
}

/**
 * Admin-only: set a *chosen* six-digit PIN for a member — for the member
 * who asks for a specific code. ``ResetPinButton`` is the other half: it
 * issues a random one and shows it.
 *
 * The backend handles role enforcement (403 if caller isn't admin),
 * so this button can be rendered for any member — the server is the
 * source of truth for authorization.
 *
 * The button is only a trigger. The dialog it opens lives above the
 * member list, so it survives the list changing under it — a search that
 * filters the row away used to take the open dialog with it.
 */
export function SetPinButton({ memberId, memberName }: Props) {
  const { t } = useLocale();
  const { openSetPin } = useMemberPinDialog();

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className="rounded-md hover:bg-muted h-8 w-8"
      onClick={() => openSetPin({ id: memberId, name: memberName })}
      data-testid={`set-pin-${memberId}`}
      title={t("members.setPin.button")}
      aria-label={t("members.setPin.button")}
    >
      <KeySquare className="h-4 w-4" />
    </Button>
  );
}
