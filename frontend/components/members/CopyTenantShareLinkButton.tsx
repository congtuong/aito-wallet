"use client";

import { useState } from "react";
import { Loader2, Share2 } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { shareTokenApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  tenantId: string;
  className?: string;
}

/**
 * Copies the tenant's portal link (`/t/{tenantId}/share?share_token=…`) to
 * the clipboard. This is the ONE link a group shares: every member opens
 * it, types their own phone number and their PIN, and is in.
 *
 * The tenant share token is fetched on demand (the backend decides who
 * may read it), so a failure surfaces as a toast instead of a broken
 * button.
 */
export function CopyTenantShareLinkButton({ tenantId, className }: Props) {
  const { t } = useLocale();
  const [busy, setBusy] = useState(false);

  const handleCopy = async () => {
    setBusy(true);
    try {
      const res = await shareTokenApi.get(tenantId);
      if (!res.share_token) {
        toast.error(t("members.shareMissing"));
        return;
      }
      const query = new URLSearchParams({ share_token: res.share_token });
      const base = window.location.origin.replace(/\/+$/, "");
      const url = `${base}/t/${tenantId}/share?${query.toString()}`;
      await navigator.clipboard.writeText(url);
      toast.success(t("members.shareCopied"));
    } catch {
      toast.error(t("members.shareFailed"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button
      type="button"
      variant="outline"
      className={className}
      onClick={handleCopy}
      disabled={busy}
      title={t("members.shareLink")}
      aria-label={t("members.shareLink")}
      data-testid="copy-tenant-share-link"
    >
      {busy ? (
        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
      ) : (
        <Share2 className="mr-2 h-4 w-4" />
      )}
      {t("members.shareLink")}
    </Button>
  );
}
