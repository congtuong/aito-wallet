"use client";

import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { Landmark } from "lucide-react";

import { formatVnd } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import type { NotificationResponse } from "@/components/notifications/types/notification";

interface NotificationSettlementCardProps {
  notification: NotificationResponse;
  /** Portal readers must open the share page, not the management app. */
  preferShareLink?: boolean;
}

function textValue(metadata: Record<string, unknown>, key: string): string | null {
  const value = metadata[key];
  return typeof value === "string" && value ? value : null;
}

function numberValue(
  metadata: Record<string, unknown>,
  key: string,
): number | null {
  const value = metadata[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/**
 * The payment instructions carried by a ``cash_out_closed`` notification.
 *
 * The QR is rendered from the payload the close path already stored, so the
 * member does not have to leave the inbox to find the amount, bank account or
 * transfer content. When no bank source was configured the card falls back to
 * the deep link instead of pretending there is a QR.
 */
export function NotificationSettlementCard({
  notification,
  preferShareLink = false,
}: NotificationSettlementCardProps) {
  const { t } = useLocale();
  const [renderedQr, setRenderedQr] = useState<{
    payload: string;
    url: string;
  } | null>(null);

  const metadata = (notification.notif_metadata ?? {}) as Record<string, unknown>;
  const shareAmount = numberValue(metadata, "share_amount");
  const totalAmount = numberValue(metadata, "total_amount");
  const payerName = textValue(metadata, "payer_name");
  const transferContent = textValue(metadata, "transfer_content");
  const qrPayload = textValue(metadata, "qr_payload");
  const bankDetails = (metadata.bank_details ?? null) as Record<
    string,
    unknown
  > | null;
  const links = (metadata.links ?? null) as Record<string, unknown> | null;

  const appLink = typeof links?.app === "string" ? links.app : null;
  const shareLink = typeof links?.share === "string" ? links.share : null;
  const href = preferShareLink
    ? (shareLink ?? appLink)
    : (appLink ?? shareLink);

  const bankName =
    textValue(bankDetails ?? {}, "bank_short_name") ??
    textValue(bankDetails ?? {}, "bank_name") ??
    textValue(bankDetails ?? {}, "bank_bin");
  const bankAccountNumber = textValue(bankDetails ?? {}, "bank_account_number");
  const bankAccountName = textValue(bankDetails ?? {}, "bank_account_name");

  useEffect(() => {
    if (!qrPayload) return;
    let cancelled = false;
    QRCode.toDataURL(qrPayload, { margin: 2, width: 220 })
      .then((url) => {
        if (!cancelled) setRenderedQr({ payload: qrPayload, url });
      })
      .catch((error) => {
        console.error("Failed to render settlement QR:", error);
      });
    return () => {
      cancelled = true;
    };
  }, [qrPayload]);

  // Never show one notification's QR under another notification's amount.
  const qrDataUrl =
    renderedQr && renderedQr.payload === qrPayload ? renderedQr.url : null;

  if (notification.type !== "cash_out_closed") return null;
  if (
    shareAmount === null &&
    !qrPayload &&
    !bankAccountNumber &&
    !href
  ) {
    return null;
  }

  return (
    <div className="rounded-xl border bg-card/70 p-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <p className="text-xs text-muted-foreground">
            {t("notifications.settlement.amount")}
          </p>
          <p className="text-lg font-semibold">
            {formatVnd(shareAmount ?? 0)}
          </p>
          {totalAmount !== null ? (
            <p className="text-xs text-muted-foreground">
              {t("notifications.settlement.total")}: {formatVnd(totalAmount)}
            </p>
          ) : null}
          {payerName ? (
            <p className="text-xs text-muted-foreground">
              {t("notifications.settlement.payer")}: {payerName}
            </p>
          ) : null}
        </div>
        {qrDataUrl ? (
          <img
            src={qrDataUrl}
            alt={t("notifications.settlement.qrAlt")}
            className="h-24 w-24 rounded-lg border bg-white p-1"
          />
        ) : null}
      </div>

      {bankAccountNumber ? (
        <div className="mt-3 space-y-1 border-t pt-3 text-sm">
          <p className="flex items-center gap-2 font-medium">
            <Landmark className="h-4 w-4 text-primary" />
            {bankName ?? t("notifications.settlement.bank")}
          </p>
          <p className="text-muted-foreground">
            {t("notifications.settlement.accountNumber")}:{" "}
            <span className="font-medium text-foreground">
              {bankAccountNumber}
            </span>
          </p>
          {bankAccountName ? (
            <p className="text-muted-foreground">
              {t("notifications.settlement.accountName")}:{" "}
              <span className="font-medium text-foreground">
                {bankAccountName}
              </span>
            </p>
          ) : null}
        </div>
      ) : (
        <p className="mt-3 border-t pt-3 text-xs text-muted-foreground">
          {t("notifications.settlement.noBank")}
        </p>
      )}

      {transferContent ? (
        <p className="mt-2 text-xs text-muted-foreground">
          {t("notifications.settlement.transferContent")}:{" "}
          <span className="font-mono text-foreground">{transferContent}</span>
        </p>
      ) : null}

      {href ? (
        <a
          href={href}
          className="mt-3 inline-flex rounded-lg bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:bg-primary/90"
        >
          {t("notifications.settlement.payNow")}
        </a>
      ) : null}
    </div>
  );
}
