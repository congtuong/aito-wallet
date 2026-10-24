"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, Eye, EyeOff, RefreshCw } from "lucide-react";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { Separator } from "@/components/settings/ui/separator";
import { webhookSecretApi } from "@/components/settings/api/webhook-secret";

interface WebhookConfigFormProps {
  userId: string;
  t: (key: string) => string;
  onConfigChange: (isConfigured: boolean) => void;
}

export function WebhookConfigForm({
  userId,
  t,
  onConfigChange,
}: WebhookConfigFormProps) {
  const [webhookSecret, setWebhookSecret] = useState<string | null>(null);
  const [showSecret, setShowSecret] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);

  const apiBase = process.env.NEXT_PUBLIC_API_URL || (typeof window !== "undefined" ? window.location.origin : "");
  const webhookEndpoint = `${apiBase}/api/webhooks/sepay/${userId}`;

  useEffect(() => {
    async function loadWebhookSecret() {
      try {
        const data = await webhookSecretApi.get();
        setWebhookSecret(data.webhook_secret);
        onConfigChange(Boolean(data.webhook_secret));
      } catch (error) {
        console.error("Failed to load webhook secret:", error);
      }
    }

    if (userId) {
      loadWebhookSecret();
    }
  }, [userId]);

  async function handleCopyWebhookEndpoint() {
    try {
      await navigator.clipboard.writeText(webhookEndpoint);
      toast.success(t("profile.webhook.toast.endpointCopied"));
    } catch (error) {
      console.error("Failed to copy webhook endpoint:", error);
      toast.error(t("profile.webhook.toast.endpointCopyFailed"));
    }
  }

  async function handleCopyWebhookSecret() {
    if (!webhookSecret) return;
    try {
      await navigator.clipboard.writeText(webhookSecret);
      toast.success(t("profile.webhook.toast.secretCopied"));
    } catch (error) {
      console.error("Failed to copy webhook secret:", error);
      toast.error(t("profile.webhook.toast.secretCopyFailed"));
    }
  }

  async function handleRegenerateWebhookSecret() {
    if (!confirm(t("profile.webhook.regenerateConfirm"))) return;

    try {
      setIsRegenerating(true);
      const data = await webhookSecretApi.regenerate();
      setWebhookSecret(data.webhook_secret);
      setShowSecret(true);
      onConfigChange(true);
      toast.success(t("profile.webhook.toast.secretRegenerated"));
    } catch (error) {
      console.error("Failed to regenerate webhook secret:", error);
      toast.error(t("profile.webhook.toast.secretRegenerateFailed"));
    } finally {
      setIsRegenerating(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="webhook-endpoint">{t("profile.webhook.endpoint")}</Label>
        <div className="flex gap-2">
          <Input
            id="webhook-endpoint"
            value={webhookEndpoint}
            readOnly
            className="font-mono text-xs"
          />
          <Button
            onClick={handleCopyWebhookEndpoint}
            variant="outline"
            aria-label="Copy webhook endpoint"
            title="Copy webhook endpoint"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      <Separator />

      <div className="space-y-2">
        <Label htmlFor="webhook-secret">{t("profile.webhook.secret")}</Label>
        <div className="flex gap-2">
          <Input
            id="webhook-secret"
            type={showSecret ? "text" : "password"}
            value={webhookSecret || ""}
            readOnly
            className="font-mono text-xs"
            placeholder={t("profile.webhook.secretPlaceholder")}
          />
          <Button
            onClick={() => setShowSecret(!showSecret)}
            variant="outline"
            title={
              showSecret
                ? t("profile.webhook.secretHide")
                : t("profile.webhook.secretReveal")
            }
            aria-label={
              showSecret
                ? t("profile.webhook.secretHide")
                : t("profile.webhook.secretReveal")
            }
          >
            {showSecret ? (
              <EyeOff className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Eye className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
          <Button
            onClick={handleCopyWebhookSecret}
            variant="outline"
            disabled={!webhookSecret}
            aria-label="Copy webhook secret"
            title="Copy webhook secret"
          >
            <Copy className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
        <div className="flex gap-2 mt-2">
          <Button
            onClick={handleRegenerateWebhookSecret}
            variant="outline"
            disabled={isRegenerating}
          >
            <RefreshCw className="h-4 w-4 mr-2" />
            {t("profile.webhook.regenerate")}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          {t("profile.webhook.secretHelp")}
        </p>
      </div>
    </div>
  );
}
