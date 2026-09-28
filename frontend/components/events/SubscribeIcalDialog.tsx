"use client";

import { useEffect, useState } from "react";
import { Copy, ExternalLink, Loader2, RefreshCw, Rss } from "lucide-react";
import { toast } from "sonner";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { shareTokenApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenantId: string;
}

export function SubscribeIcalDialog({ open, onOpenChange, tenantId }: Props) {
  const { t } = useLocale();
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [rotating, setRotating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const feedUrl = token
    ? `${typeof window !== "undefined" ? window.location.origin : ""}/api/tenants/${tenantId}/events.ics?token=${token}`
    : "";

  const googleUrl = token
    ? `https://calendar.google.com/calendar/r?cid=${encodeURIComponent(feedUrl)}`
    : "";

  // Same share_token also gates the ghost portal — admins can hand this URL to
  // members without CourtPay accounts. Rotating the token invalidates it.
  const shareLink = token
    ? `${typeof window !== "undefined" ? window.location.origin : ""}/share/${tenantId}?share_token=${token}`
    : "";

  // Load token each time the dialog opens (cheap; backend returns existing token).
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    shareTokenApi
      .get(tenantId)
      .then((res) => {
        if (cancelled) return;
        setToken(res.share_token);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : String(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, tenantId]);

  const handleCopy = async () => {
    if (!feedUrl) return;
    try {
      await navigator.clipboard.writeText(feedUrl);
      toast.success(t("events.subscribe.copied"));
    } catch {
      toast.error(t("events.subscribe.copyFailed"));
    }
  };

  const handleCopyShareLink = async () => {
    if (!shareLink) return;
    try {
      await navigator.clipboard.writeText(shareLink);
      toast.success(t("events.subscribe.copied"));
    } catch {
      toast.error(t("events.subscribe.copyFailed"));
    }
  };

  const handleRotate = async () => {
    setRotating(true);
    try {
      const res = await shareTokenApi.rotate(tenantId);
      setToken(res.share_token);
      toast.success(t("events.subscribe.rotated"));
    } catch (err) {
      toast.error(
        err instanceof Error ? err.message : t("events.subscribe.rotateFailed"),
      );
    } finally {
      setRotating(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Rss className="h-4 w-4 text-primary" />
            {t("events.subscribe.title")}
          </DialogTitle>
          <DialogDescription>
            {t("events.subscribe.subtitle")}
          </DialogDescription>
        </DialogHeader>

        {loading ? (
          <div className="flex items-center justify-center py-8 gap-2 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            {t("common.loading")}
          </div>
        ) : error ? (
          <div className="text-sm text-destructive py-4">{error}</div>
        ) : (
          <div className="space-y-4 py-2">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {t("events.subscribe.feedUrl")}
              </label>
              <div className="flex items-center gap-2">
                <code className="flex-1 text-[11px] font-mono bg-muted px-3 py-2 rounded-md border border-border break-all min-w-0">
                  {feedUrl}
                </code>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 shrink-0"
                  onClick={handleCopy}
                  disabled={!feedUrl}
                >
                  <Copy className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {t("events.subscribe.shareLink")}
              </label>
              <div className="flex items-center gap-2">
                <code className="flex-1 text-[11px] font-mono bg-muted px-3 py-2 rounded-md border border-border break-all min-w-0">
                  {shareLink}
                </code>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 shrink-0"
                  onClick={handleCopyShareLink}
                  disabled={!shareLink}
                >
                  <Copy className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {t("events.subscribe.deepLinks")}
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <a
                  href={googleUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex-1 inline-flex items-center justify-center gap-2 h-9 px-3 rounded-md border border-border bg-background hover:bg-muted text-xs font-medium transition-colors"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Google Calendar
                </a>
                <span
                  className="flex-1 inline-flex items-center justify-center gap-2 h-9 px-3 rounded-md border border-dashed border-border bg-muted/30 text-xs font-medium text-muted-foreground"
                  title={t("events.subscribe.appleHint")}
                >
                  {t("events.subscribe.apple")}
                </span>
              </div>
              <p className="text-[11px] text-muted-foreground leading-relaxed">
                {t("events.subscribe.appleHint")}
              </p>
            </div>

            <div className="border-t border-border pt-3 flex items-center justify-between gap-3">
              <div className="text-xs text-muted-foreground">
                {t("events.subscribe.rotateHelp")}
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8"
                onClick={handleRotate}
                disabled={rotating}
              >
                {rotating ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" />
                )}
                {t("events.subscribe.rotate")}
              </Button>
            </div>
          </div>
        )}

        <DialogFooter>
          <Button
            type="button"
            variant="ghost"
            onClick={() => onOpenChange(false)}
          >
            {t("common.cancel")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
