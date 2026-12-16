"use client";

import { useEffect, useRef, useState } from "react";
import QRCode from "qrcode";
import { Copy, ExternalLink, RotateCw, Loader2 } from "lucide-react";
import { toast } from "sonner";

import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { shareTokenApi } from "@/components/events/api/share-token";
import { useLocale } from "@/components/members/context/locale-context";

interface QrCardProps {
  tenantId: string;
  tenantName?: string;
  joinBaseUrl?: string;
}

export function QrCard({ tenantId, tenantName, joinBaseUrl }: QrCardProps) {
  const { t } = useLocale();
  const tRef = useRef(t);
  tRef.current = t;
  const [token, setToken] = useState<string | null>(null);
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRotating, setIsRotating] = useState(false);

  const origin =
    joinBaseUrl ??
    (typeof window !== "undefined" ? window.location.origin : "");
  // Canonical share-portal URL — same shape as the URL admins copy from
  // the members page (`/t/{tid}/share?share_token=…`). Recipients land on
  // the brand panel with the Onboard CTA; earlier `/join/qr?t=…&tid=…`
  // shape worked via the legacy redirect stub but skipped the share page.
  // `name` pre-fills the brand card on first paint before the tenant fetch
  // resolves (purely cosmetic; the server payload remains the source of truth).
  const joinUrl = token
    ? `${origin}/t/${tenantId}/share?share_token=${encodeURIComponent(token)}${
        tenantName
          ? `&name=${encodeURIComponent(tenantName)}`
          : ""
      }`
    : null;

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const res = await shareTokenApi.get(tenantId);
        if (!cancelled) setToken(res.share_token ?? null);
      } catch (err) {
        console.error("Failed to load share token", err);
        toast.error(tRef.current("settings.qr.loadFailed"));
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
    // Load once per tenant; locale changes only alter copy, not the token.
  }, [tenantId]);

  useEffect(() => {
    if (!joinUrl) {
      setQrUrl(null);
      return;
    }
    let cancelled = false;
    QRCode.toDataURL(joinUrl, { width: 240, margin: 1 })
      .then((url) => {
        if (!cancelled) setQrUrl(url);
      })
      .catch((err) => {
        if (!cancelled) console.error("qr render failed", err);
      });
    return () => {
      cancelled = true;
    };
  }, [joinUrl]);

  async function handleCopy() {
    if (!joinUrl) return;
    try {
      await navigator.clipboard.writeText(joinUrl);
      toast.success(t("settings.qr.copied"));
    } catch {
      toast.error(t("settings.qr.copyFailed"));
    }
  }

  async function handleRotate() {
    setIsRotating(true);
    try {
      const res = await shareTokenApi.rotate(tenantId);
      setToken(res.share_token);
      toast.success(t("settings.qr.rotated"));
    } catch (err) {
      console.error("Failed to rotate share token", err);
      toast.error(t("settings.qr.rotateFailed"));
    } finally {
      setIsRotating(false);
    }
  }

  return (
    <div className="space-y-2">
      <Label htmlFor="qrJoinUrl">{t("settings.qr.title")}</Label>
      <div className="flex flex-col items-center gap-3 rounded-2xl border p-4">
        {isLoading ? (
          <div className="h-56 w-56 flex items-center justify-center text-muted-foreground">
            <Loader2 className="h-6 w-6 animate-spin" />
          </div>
        ) : qrUrl ? (
          <img
            src={qrUrl}
            alt={t("settings.qr.alt")}
            className="h-56 w-56"
          />
        ) : (
          <div className="h-56 w-56 flex items-center justify-center text-xs text-muted-foreground text-center px-2">
            {t("settings.qr.unavailable")}
          </div>
        )}

        <div className="flex w-full items-center gap-2">
          <Input
            id="qrJoinUrl"
            value={joinUrl ?? ""}
            readOnly
            className="font-mono text-xs"
          />
          <Button
            variant="outline"
            size="icon"
            onClick={handleCopy}
            disabled={!joinUrl}
            aria-label="Copy join link"
            title="Copy join link"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
          {joinUrl && (
            <a href={joinUrl} target="_blank" rel="noreferrer">
              <Button
                variant="outline"
                size="icon"
                aria-label="Open join link"
                title="Open join link"
              >
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
              </Button>
            </a>
          )}
        </div>

        <Button
          variant="outline"
          onClick={handleRotate}
          disabled={isRotating}
          className="w-full"
        >
          <RotateCw className="mr-2 h-4 w-4" />
          {isRotating ? t("settings.qr.rotating") : t("settings.qr.rotate")}
        </Button>

        <p className="text-xs text-muted-foreground text-center">
          {t("settings.qr.description")}
        </p>
      </div>
    </div>
  );
}
