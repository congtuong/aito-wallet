"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import {
  Landmark,
  Loader2,
  Copy,
  Eye,
  EyeOff,
  RefreshCw,
  Webhook,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { userBankAccountApi, bankListApi, webhookSecretApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useLocale } from "@/lib/locale-context";
import { maskBankAccountNumber } from "@/lib/bank-transfer";
import type { UserBankAccountResponse, BankOption } from "@/lib/types";
import { BankSelector } from "@/components/bank-configs/BankSelector";
import gsap from "gsap";

export default function ProfilePage() {
  const { user, accessToken } = useAuth();
  const { t } = useLocale();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [bankAccount, setBankAccount] =
    useState<UserBankAccountResponse | null>(null);
  const [bankBin, setBankBin] = useState("");
  const [bankAccountNumber, setBankAccountNumber] = useState("");
  const [bankAccountName, setBankAccountName] = useState("");
  const [isLoadingBankAccount, setIsLoadingBankAccount] = useState(true);
  const [isSavingBankAccount, setIsSavingBankAccount] = useState(false);
  const [bankOptions, setBankOptions] = useState<BankOption[]>([]);

  // Webhook state
  const [webhookSecret, setWebhookSecret] = useState<string | null>(null);
  const [showSecret, setShowSecret] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);

  const cardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (user) {
      setName(user.name || "");
      setEmail(user.email || "");
      setPhone(user.phone || "");
    }
  }, [user]);

  useEffect(() => {
    async function loadBankAccount() {
      try {
        setIsLoadingBankAccount(true);
        const data = await userBankAccountApi.get();
        setBankAccount(data);
        setBankBin(data.bank_bin ?? "");
        setBankAccountNumber(data.bank_account_number ?? "");
        setBankAccountName(data.bank_account_name ?? "");
      } catch (error) {
        console.error("Failed to load bank account:", error);
        toast.error(t("profile.bank.toast.loadFailed"));
      } finally {
        setIsLoadingBankAccount(false);
      }
    }

    if (user) {
      loadBankAccount();
      bankListApi.list().then(setBankOptions).catch(console.error);
    }
  }, [user, t]);

  useEffect(() => {
    async function loadWebhookSecret() {
      try {
        const data = await webhookSecretApi.get();
        setWebhookSecret(data.webhook_secret);
      } catch (error) {
        console.error("Failed to load webhook secret:", error);
      }
    }

    if (user) {
      loadWebhookSecret();
    }
  }, [user]);

  useEffect(() => {
    if (!cardRef.current) return;

    const ctx = gsap.context(() => {
      gsap.from(cardRef.current!.children, {
        opacity: 0,
        y: 20,
        stagger: 0.1,
        duration: 0.4,
        ease: "power2.out",
      });
    }, cardRef);
    return () => ctx.revert();
  }, []);

  async function handleUpdateProfile() {
    if (!name.trim()) {
      toast.error(t("profile.accountInfo.toast.nameEmpty"));
      return;
    }

    if (!email.trim()) {
      toast.error(t("profile.accountInfo.toast.emailEmpty"));
      return;
    }

    try {
      setIsSaving(true);
      // Note: The API doesn't have an update endpoint, but this is a UI placeholder
      // In a real implementation, you would call authApi.update() or similar
      await new Promise((resolve) => setTimeout(resolve, 500)); // Simulate API call
      toast.success(t("profile.accountInfo.toast.updated"));
    } catch (error) {
      console.error("Failed to update profile:", error);
      toast.error(t("profile.accountInfo.toast.updateFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSaveBankAccount() {
    const trimmedBankBin = bankBin.trim();
    const trimmedBankAccountNumber = bankAccountNumber.trim();
    const trimmedBankAccountName = bankAccountName.trim();

    const hasAnyValue = Boolean(
      trimmedBankBin || trimmedBankAccountNumber || trimmedBankAccountName,
    );
    if (
      hasAnyValue &&
      (!trimmedBankBin || !trimmedBankAccountNumber || !trimmedBankAccountName)
    ) {
      toast.error(t("profile.bank.toast.incomplete"));
      return;
    }

    try {
      setIsSavingBankAccount(true);
      const updated = await userBankAccountApi.update({
        bank_bin: trimmedBankBin || null,
        bank_account_number: trimmedBankAccountNumber || null,
        bank_account_name: trimmedBankAccountName || null,
      });
      setBankAccount(updated);
      setBankBin(updated.bank_bin ?? "");
      setBankAccountNumber(updated.bank_account_number ?? "");
      setBankAccountName(updated.bank_account_name ?? "");
      toast.success(
        updated.is_configured
          ? t("profile.bank.toast.saved")
          : t("profile.bank.toast.cleared"),
      );
    } catch (error) {
      console.error("Failed to save bank account:", error);
      toast.error(t("profile.bank.toast.saveFailed"));
    } finally {
      setIsSavingBankAccount(false);
    }
  }

  const apiBase = process.env.NEXT_PUBLIC_API_URL || window.location.origin;
  const webhookEndpoint = `${apiBase}/api/webhooks/sepay/${user?.id || ""}`;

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
      toast.success(t("profile.webhook.toast.secretRegenerated"));
    } catch (error) {
      console.error("Failed to regenerate webhook secret:", error);
      toast.error(t("profile.webhook.toast.secretRegenerateFailed"));
    } finally {
      setIsRegenerating(false);
    }
  }

  if (!user) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">Loading profile...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">{t("profile.title")}</h1>
        <p className="text-muted-foreground mt-1">{t("profile.subtitle")}</p>
      </div>

      <div ref={cardRef} className="max-w-5xl">
        <Card className="bg-card">
          <CardHeader>
            <CardTitle>{t("profile.accountInfo.title")}</CardTitle>
            <CardDescription>{t("profile.accountInfo.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="name">{t("profile.accountInfo.name")}</Label>
              <Input
                id="name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={t("profile.accountInfo.namePlaceholder")}
                className="bg-background"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="email">{t("profile.accountInfo.email")}</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder={t("profile.accountInfo.emailPlaceholder")}
                className="bg-background"
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="phone">{t("profile.accountInfo.phone")}</Label>
              <Input
                id="phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder={t("profile.accountInfo.phonePlaceholder")}
                className="bg-background"
              />
            </div>

            <div className="pt-4">
              <Button onClick={handleUpdateProfile} disabled={isSaving}>
                {isSaving
                  ? t("profile.accountInfo.saving")
                  : t("profile.accountInfo.save")}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="mt-6 bg-card">
          <CardHeader>
            <CardTitle>{t("profile.details.title")}</CardTitle>
            <CardDescription>{t("profile.details.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center justify-between py-2 border-b">
              <span className="text-sm text-muted-foreground">
                {t("profile.details.userId")}
              </span>
              <span className="text-sm font-mono text-foreground">
                {user.id}
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b">
              <span className="text-sm text-muted-foreground">
                {t("profile.details.memberSince")}
              </span>
              <span className="text-sm text-foreground">
                {new Date(user.created_at).toLocaleDateString()}
              </span>
            </div>
            <div className="flex items-center justify-between py-2">
              <span className="text-sm text-muted-foreground">
                {t("profile.details.authToken")}
              </span>
              <span className="text-sm font-mono text-xs text-foreground">
                {accessToken
                  ? `${accessToken.slice(0, 10)}...`
                  : "Not available"}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card className="mt-6 bg-card">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Landmark className="h-5 w-5" />
              {t("profile.bank.title")}
            </CardTitle>
            <CardDescription>{t("profile.bank.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoadingBankAccount ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                {t("profile.bank.loading")}
              </div>
            ) : (
              <>
                <div className="grid gap-4 md:grid-cols-1">
                  <BankSelector
                    value={bankBin}
                    bankList={bankOptions}
                    onChange={(bank) => {
                      setBankBin(bank.bin);
                    }}
                    label={t("profile.bank.bank")}
                    placeholder={t("profile.bank.bankPlaceholder")}
                  />
                  <div className="grid gap-4 md:grid-cols-2">
                    <div className="space-y-2">
                      <Label htmlFor="bankAccountNumber">
                        {t("profile.bank.accountNumber")}
                      </Label>
                      <Input
                        id="bankAccountNumber"
                        value={bankAccountNumber}
                        onChange={(e) => setBankAccountNumber(e.target.value)}
                        placeholder={t("profile.bank.accountNumberPlaceholder")}
                        className="bg-background"
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="bankAccountName">
                        {t("profile.bank.accountName")}
                      </Label>
                      <Input
                        id="bankAccountName"
                        value={bankAccountName}
                        onChange={(e) => setBankAccountName(e.target.value)}
                        placeholder={t("profile.bank.accountNamePlaceholder")}
                        className="bg-background"
                      />
                    </div>
                  </div>
                </div>

                <div className="rounded-lg border bg-muted/30 p-4 text-sm">
                  <div className="flex items-center justify-between gap-4">
                    <span className="text-muted-foreground">
                      {t("profile.bank.status")}
                    </span>
                    <span className="font-medium text-foreground">
                      {bankAccount?.is_configured
                        ? t("profile.bank.configured")
                        : t("profile.bank.notConfigured")}
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between gap-4">
                    <span className="text-muted-foreground">
                      {t("profile.bank.storedAccount")}
                    </span>
                    <span className="font-mono text-foreground">
                      {maskBankAccountNumber(bankAccount?.bank_account_number)}
                    </span>
                  </div>
                </div>

                <div className="flex gap-2">
                  <Button
                    onClick={handleSaveBankAccount}
                    disabled={isSavingBankAccount}
                  >
                    {isSavingBankAccount
                      ? t("profile.bank.saving")
                      : t("profile.bank.save")}
                  </Button>
                  <Button
                    variant="outline"
                    disabled={isSavingBankAccount}
                    onClick={() => {
                      setBankBin("");
                      setBankAccountNumber("");
                      setBankAccountName("");
                    }}
                  >
                    {t("profile.bank.clear")}
                  </Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card className="mt-6 bg-card">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Webhook className="h-5 w-5" />
              {t("profile.webhook.title")}
            </CardTitle>
            <CardDescription>{t("profile.webhook.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="webhook-endpoint" className="text-sm font-medium">
                {t("profile.webhook.endpoint")}
              </label>
              <div className="flex gap-2">
                <Input
                  id="webhook-endpoint"
                  value={webhookEndpoint}
                  readOnly
                  className="font-mono text-xs"
                />
                <Button onClick={handleCopyWebhookEndpoint} variant="outline">
                  <Copy className="h-4 w-4" />
                </Button>
              </div>
            </div>

            <Separator />

            <div className="space-y-2">
              <label htmlFor="webhook-secret" className="text-sm font-medium">
                {t("profile.webhook.secret")}
              </label>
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
                >
                  {showSecret ? (
                    <EyeOff className="h-4 w-4" />
                  ) : (
                    <Eye className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  onClick={handleCopyWebhookSecret}
                  variant="outline"
                  disabled={!webhookSecret}
                >
                  <Copy className="h-4 w-4" />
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
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
