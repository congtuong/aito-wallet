"use client";

import { useState } from "react";
import { Link2, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { shareTokenApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { buildMemberPinLink } from "@/components/members/helpers/member-pin-link";

interface Props {
  tenantId: string;
  memberId: string;
  /** Extra classes for the icon button (the row variant differs). */
  className?: string;
}

/**
 * Copies the per-member sign-in link (`/t/{tenantId}/share/pin?…&member_id=…`)
 * to the clipboard so the admin can send it straight to that member —
 * the guest then only has to type their PIN.
 *
 * The tenant share token is fetched on demand (the backend decides who
 * may read it), so a failure surfaces as a toast instead of a broken
 * button.
 */
export function CopyMemberPinLinkButton({
  tenantId,
  memberId,
  className,
}: Props) {
  const { t } = useLocale();
  const [busy, setBusy] = useState(false);

  const handleCopy = async () => {
    setBusy(true);
    try {
      const res = await shareTokenApi.get(tenantId);
      if (!res.share_token) {
        toast.error(t("members.pinLink.missing"));
        return;
      }
      const url = buildMemberPinLink({
        origin: window.location.origin,
        tenantId,
        shareToken: res.share_token,
        memberId,
      });
      await navigator.clipboard.writeText(url);
      toast.success(t("members.pinLink.copied"));
    } catch {
      toast.error(t("members.pinLink.failed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className={className}
      onClick={handleCopy}
      disabled={busy}
      title={t("members.pinLink.button")}
      aria-label={t("members.pinLink.button")}
      data-testid={`copy-pin-link-${memberId}`}
    >
      {busy ? (
        <Loader2 className="h-4 w-4 animate-spin" />
      ) : (
        <Link2 className="h-4 w-4" />
      )}
    </Button>
  );
}
