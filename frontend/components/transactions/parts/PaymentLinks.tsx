"use client";

import { useMemo, useState } from "react";
import { ExternalLink, Wallet } from "lucide-react";

import { useLocale } from "@/components/members/context/locale-context";
import {
  buildBankAppLink,
  VIETQR_AUTOFILL_APPS,
  VIETQR_BANK_APPS,
  VIETQR_LAUNCH_ONLY_APPS,
} from "@/lib/payments/vietqr";

export interface PaymentLinksBank {
  bankCode: string;
  accountNumber: string;
  accountName?: string | null;
  /** The memo encoded in the QR (`BM…` / `STL…`), reused by the launcher. */
  content: string;
}

export interface PaymentLinksProps {
  bank?: PaymentLinksBank | null;
  amount?: number | null;
  /** The creditor's own MoMo receive link, when published. */
  momoLink?: string | null;
  /** The payer's saved app id (payment preference), preselected here. */
  defaultAppId?: string | null;
  /** Fired when the payer picks an app; the caller may persist it. */
  onAppSelected?: (appId: string) => void;
}

/**
 * The "pay from the phone" shortcuts under the VietQR code.
 *
 * Bank apps get the official VietQR launcher: the payer picks their own app
 * and — for the five autofill banks — lands on a prefilled transfer. MoMo has
 * no public amount-prefill link for a personal transfer, so its button only
 * opens the creditor's receive link; the amount is entered in the wallet.
 */
export function PaymentLinks({
  bank,
  amount,
  momoLink,
  defaultAppId,
  onAppSelected,
}: PaymentLinksProps) {
  const { t } = useLocale();
  // `null` = the payer has not overridden the picker yet, so their saved app
  // stays selected even if the preference arrives after the dialog mounts.
  const [chosenAppId, setChosenAppId] = useState<string | null>(null);
  const savedAppId =
    defaultAppId && VIETQR_BANK_APPS.some((app) => app.appId === defaultAppId)
      ? defaultAppId
      : "";
  const appId = chosenAppId ?? savedAppId;

  // The bank app is handed a fixed same-origin return route: the current URL
  // may carry a share token or `?next=`, and none of it belongs to a third
  // party. The route itself carries no query and no fragment.
  const returnUrl =
    typeof window === "undefined"
      ? ""
      : `${window.location.origin}/bank-return`;

  const link = useMemo(() => {
    if (!bank || !amount || amount <= 0 || !appId || !returnUrl) return null;
    try {
      return buildBankAppLink({
        appId,
        bankCode: bank.bankCode,
        accountNumber: bank.accountNumber,
        accountName: bank.accountName ?? undefined,
        amount,
        content: bank.content,
        returnUrl,
      });
    } catch {
      return null;
    }
  }, [appId, amount, bank, returnUrl]);

  const selected = [...VIETQR_AUTOFILL_APPS, ...VIETQR_LAUNCH_ONLY_APPS].find(
    (app) => app.appId === appId,
  );

  if (!bank?.bankCode && !momoLink) return null;

  return (
    <div className="w-full space-y-3 rounded-2xl border border-border/60 bg-muted/30 p-3">
      {bank?.bankCode ? (
        <div className="space-y-2">
          <label
            htmlFor="vietqr-bank-app"
            className="block text-xs font-semibold text-muted-foreground"
          >
            {t("transfer.payLinks.bankTitle")}
          </label>
          <select
            id="vietqr-bank-app"
            value={appId}
            onChange={(event) => {
              const next = event.target.value;
              setChosenAppId(next);
              if (next) onAppSelected?.(next);
            }}
            className="h-11 w-full rounded-xl border border-border bg-background px-3 text-sm font-medium"
          >
            <option value="">{t("transfer.payLinks.chooseApp")}</option>
            <optgroup label={t("transfer.payLinks.autofillGroup")}>
              {VIETQR_AUTOFILL_APPS.map((app) => (
                <option key={app.appId} value={app.appId}>
                  {app.name}
                </option>
              ))}
            </optgroup>
            <optgroup label={t("transfer.payLinks.launchOnlyGroup")}>
              {VIETQR_LAUNCH_ONLY_APPS.map((app) => (
                <option key={app.appId} value={app.appId}>
                  {app.name}
                </option>
              ))}
            </optgroup>
          </select>
          {link ? (
            <a
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-primary text-sm font-bold text-primary-foreground"
            >
              <ExternalLink className="h-4 w-4" />
              {t("transfer.payLinks.openBankApp")}
            </a>
          ) : null}
          {selected ? (
            <p className="text-[11px] font-medium text-muted-foreground">
              {selected.autofill
                ? t("transfer.payLinks.autofillHint")
                : t("transfer.payLinks.launchOnlyHint")}
            </p>
          ) : null}
        </div>
      ) : null}

      {momoLink ? (
        <div className="space-y-1">
          <a
            href={momoLink}
            target="_blank"
            rel="noopener noreferrer"
            className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#a50064] text-sm font-bold text-white"
          >
            <Wallet className="h-4 w-4" />
            {t("transfer.payLinks.momoPay")}
          </a>
          <p className="text-[11px] font-medium text-muted-foreground">
            {t("transfer.payLinks.momoHint")}
          </p>
        </div>
      ) : null}
    </div>
  );
}
