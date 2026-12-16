"use client";

import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { BankSelector } from "@/components/bank-configs/BankSelector";
import { userBankAccountApi } from "@/components/settings/api/user-bank-account";
import { useAuth } from "@/components/cash-out/context/auth";
import { bankListApi } from "@/components/settings/api/bank-list";
import { maskBankAccountNumber } from "@/components/settings/helpers/bank-transfer";
import { VIETQR_BANK_APPS } from "@/lib/payments/vietqr";
import type { UserBankAccountResponse } from "@/components/settings/types/user-bank-account";
import type { BankOption } from "@/components/bank-configs/types/bank-list";

interface BankConfigFormProps {
  t: (key: string) => string;
  onConfigChange: (isConfigured: boolean, details: string) => void;
}

export function BankConfigForm({ t, onConfigChange }: BankConfigFormProps) {
  const { setPreferredBankApp: syncPreferredBankApp } = useAuth();
  const tRef = useRef(t);
  tRef.current = t;
  const onConfigChangeRef = useRef(onConfigChange);
  onConfigChangeRef.current = onConfigChange;
  const [bankAccount, setBankAccount] =
    useState<UserBankAccountResponse | null>(null);
  const [bankBin, setBankBin] = useState("");
  const [bankAccountNumber, setBankAccountNumber] = useState("");
  const [bankAccountName, setBankAccountName] = useState("");
  const [momoLink, setMomoLink] = useState("");
  const [preferredBankApp, setPreferredBankApp] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [bankOptions, setBankOptions] = useState<BankOption[]>([]);

  useEffect(() => {
    let cancelled = false;
    async function loadBankAccount() {
      try {
        setIsLoading(true);
        const [data, options] = await Promise.all([
          userBankAccountApi.get(),
          bankListApi.list(),
        ]);
        if (cancelled) return;
        setBankAccount(data);
        setBankBin(data.bank_bin ?? "");
        setBankAccountNumber(data.bank_account_number ?? "");
        setBankAccountName(data.bank_account_name ?? "");
        setMomoLink(data.momo_link ?? "");
        setPreferredBankApp(data.preferred_bank_app ?? "");
        setBankOptions(options);

        // Notify parent of initial status
        updateParentSummary(data, options, data.bank_bin ?? "");
      } catch (error) {
        if (cancelled) return;
        console.error("Failed to load bank account:", error);
        toast.error(tRef.current("profile.bank.toast.loadFailed"));
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    loadBankAccount();
    return () => {
      cancelled = true;
    };
    // Load once per mount; locale changes only alter copy, not the account.
  }, []);

  const updateParentSummary = (
    account: UserBankAccountResponse | null,
    options: BankOption[],
    bin: string
  ) => {
    if (!account?.is_configured) {
      onConfigChangeRef.current(false, "");
      return;
    }
    const selectedBank = options.find((b) => b.bin === bin);
    const bankName = selectedBank
      ? selectedBank.shortName || selectedBank.name
      : bin || "";
    const masked = maskBankAccountNumber(account.bank_account_number);
    onConfigChangeRef.current(
      true,
      bankName ? `${bankName} • ${masked}` : masked,
    );
  };

  async function handleSaveBankAccount() {
    const trimmedBankBin = bankBin.trim();
    const trimmedBankAccountNumber = bankAccountNumber.trim();
    const trimmedBankAccountName = bankAccountName.trim();
    const trimmedMomoLink = momoLink.trim();

    const hasAnyValue = Boolean(
      trimmedBankBin || trimmedBankAccountNumber || trimmedBankAccountName
    );
    if (
      hasAnyValue &&
      (!trimmedBankBin || !trimmedBankAccountNumber || !trimmedBankAccountName)
    ) {
      toast.error(t("profile.bank.toast.incomplete"));
      return;
    }

    try {
      setIsSaving(true);
      const updated = await userBankAccountApi.update({
        bank_bin: trimmedBankBin || null,
        bank_account_number: trimmedBankAccountNumber || null,
        bank_account_name: trimmedBankAccountName || null,
        momo_link: trimmedMomoLink || null,
        preferred_bank_app: preferredBankApp || null,
      });
      setBankAccount(updated);
      setBankBin(updated.bank_bin ?? "");
      setBankAccountNumber(updated.bank_account_number ?? "");
      setBankAccountName(updated.bank_account_name ?? "");
      setMomoLink(updated.momo_link ?? "");
      setPreferredBankApp(updated.preferred_bank_app ?? "");
      // The payment dialogs read the payer's app from the session, not from
      // this form: mirror the saved value so it is current without a reload.
      syncPreferredBankApp(updated.preferred_bank_app ?? null);

      // Notify parent of updated status
      updateParentSummary(updated, bankOptions, trimmedBankBin);

      // "Cleared" is about losing every setting, not about the bank account
      // being absent: a member may save only an app or a MoMo link.
      const hasSettings =
        updated.is_configured ||
        Boolean(updated.momo_link) ||
        Boolean(updated.preferred_bank_app);
      toast.success(
        hasSettings
          ? t("profile.bank.toast.saved")
          : t("profile.bank.toast.cleared")
      );
    } catch (error) {
      console.error("Failed to save bank account:", error);
      toast.error(t("profile.bank.toast.saveFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground py-4">
        <Loader2 className="h-4 w-4 animate-spin" />
        {t("profile.bank.loading")}
      </div>
    );
  }

  return (
    <div className="space-y-4">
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

      <div className="space-y-2">
        <Label htmlFor="preferredBankApp">
          {t("profile.bank.preferredApp")}
        </Label>
        <select
          id="preferredBankApp"
          value={preferredBankApp}
          onChange={(e) => setPreferredBankApp(e.target.value)}
          className="h-11 w-full rounded-xl border border-border bg-background px-3 text-sm font-medium"
        >
          <option value="">{t("profile.bank.preferredAppNone")}</option>
          {VIETQR_BANK_APPS.map((app) => (
            <option key={app.appId} value={app.appId}>
              {app.name}
            </option>
          ))}
        </select>
        <p className="text-xs text-muted-foreground">
          {t("profile.bank.preferredAppHint")}
        </p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="momoLink">{t("profile.bank.momoLink")}</Label>
        <Input
          id="momoLink"
          value={momoLink}
          onChange={(e) => setMomoLink(e.target.value)}
          placeholder={t("profile.bank.momoLinkPlaceholder")}
          className="bg-background"
        />
        <p className="text-xs text-muted-foreground">
          {t("profile.bank.momoLinkHint")}
        </p>
      </div>

      <div className="rounded-lg border bg-muted/30 p-4 text-sm">
        <div className="flex items-center justify-between gap-4">
          <span className="text-muted-foreground">{t("profile.bank.status")}</span>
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
        <Button onClick={handleSaveBankAccount} disabled={isSaving}>
          {isSaving ? t("profile.bank.saving") : t("profile.bank.save")}
        </Button>
        <Button
          variant="outline"
          disabled={isSaving}
          onClick={() => {
            setBankBin("");
            setBankAccountNumber("");
            setBankAccountName("");
            setMomoLink("");
            setPreferredBankApp("");
          }}
        >
          {t("profile.bank.clear")}
        </Button>
      </div>
    </div>
  );
}
