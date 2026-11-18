"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { BankSelector } from "@/components/bank-configs/BankSelector";
import { userBankAccountApi } from "@/components/settings/api/user-bank-account";
import { bankListApi } from "@/components/settings/api/bank-list";
import { maskBankAccountNumber } from "@/components/settings/helpers/bank-transfer";
import type { UserBankAccountResponse } from "@/components/settings/types/user-bank-account";
import type { BankOption } from "@/components/bank-configs/types/bank-list";

interface BankConfigFormProps {
  t: (key: string) => string;
  onConfigChange: (isConfigured: boolean, details: string) => void;
}

export function BankConfigForm({ t, onConfigChange }: BankConfigFormProps) {
  const [bankAccount, setBankAccount] =
    useState<UserBankAccountResponse | null>(null);
  const [bankBin, setBankBin] = useState("");
  const [bankAccountNumber, setBankAccountNumber] = useState("");
  const [bankAccountName, setBankAccountName] = useState("");
  const [momoLink, setMomoLink] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [bankOptions, setBankOptions] = useState<BankOption[]>([]);

  useEffect(() => {
    async function loadBankAccount() {
      try {
        setIsLoading(true);
        const [data, options] = await Promise.all([
          userBankAccountApi.get(),
          bankListApi.list(),
        ]);
        setBankAccount(data);
        setBankBin(data.bank_bin ?? "");
        setBankAccountNumber(data.bank_account_number ?? "");
        setBankAccountName(data.bank_account_name ?? "");
        setMomoLink(data.momo_link ?? "");
        setBankOptions(options);

        // Notify parent of initial status
        updateParentSummary(data, options, data.bank_bin ?? "");
      } catch (error) {
        console.error("Failed to load bank account:", error);
        toast.error(t("profile.bank.toast.loadFailed"));
      } finally {
        setIsLoading(false);
      }
    }

    loadBankAccount();
  }, [t]);

  const updateParentSummary = (
    account: UserBankAccountResponse | null,
    options: BankOption[],
    bin: string
  ) => {
    if (!account?.is_configured) {
      onConfigChange(false, "");
      return;
    }
    const selectedBank = options.find((b) => b.bin === bin);
    const bankName = selectedBank
      ? selectedBank.shortName || selectedBank.name
      : bin || "";
    const masked = maskBankAccountNumber(account.bank_account_number);
    onConfigChange(true, bankName ? `${bankName} • ${masked}` : masked);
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
      });
      setBankAccount(updated);
      setBankBin(updated.bank_bin ?? "");
      setBankAccountNumber(updated.bank_account_number ?? "");
      setBankAccountName(updated.bank_account_name ?? "");
      setMomoLink(updated.momo_link ?? "");

      // Notify parent of updated status
      updateParentSummary(updated, bankOptions, trimmedBankBin);

      toast.success(
        updated.is_configured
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
          }}
        >
          {t("profile.bank.clear")}
        </Button>
      </div>
    </div>
  );
}
