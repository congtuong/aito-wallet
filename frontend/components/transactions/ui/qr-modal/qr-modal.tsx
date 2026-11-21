"use client";

import { useEffect, useState, type ReactNode } from "react";
import Image from "next/image";
import QRCode from "qrcode";
import { X, Landmark, Download } from "lucide-react";
import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import { saveQrImage } from "@/lib/payments/save-qr";
import { formatVnd } from "@/lib/api";
import { cn } from "@/components/parts/helpers/utils";
import { resolveHighContrastPair } from "@/lib/ui/resolve-token-color";

/**
 * Shared QR-payment dialog primitive.
 *
 * Renders title, optional description, amount, recipient, the QR canvas
 * (generated client-side from `qrPayload` via the `qrcode` package), an
 * optional bank-info block, and a caller-supplied footer slot. Closes via
 * the top-right X (calls `onOpenChange(false)`).
 *
 * Used by the settlement and simple-transfer flows — both previously
 * duplicated the layout, QR generation, and bank-info chrome.
 */
export interface QrModalProps {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  title: string;
  description?: string;
  /** Integer VND amount rendered via `formatVnd`. Hidden when null/undefined. */
  amount?: number | null;
  recipient?: { name: string; subtitle?: string } | null;
  /** Raw text/URL encoded into the QR canvas. Empty string shows a placeholder. */
  qrPayload: string;
  bankInfo?: {
    bankName?: string;
    accountNumber?: string;
    accountHolder?: string;
  } | null;
  /** Slot for caller-supplied CTA row (e.g. Confirm Full / Send Request). */
  footer?: ReactNode;
  /** Slot for the app-launcher / wallet shortcuts under the bank info. */
  paymentLinks?: ReactNode;
  /**
   * Label for the "save QR" control. Present only in flows where the payer
   * may need to scan the code from their gallery (apps without autofill).
   */
  qrSaveLabel?: string;
  /** Visual density. `default` = standard padding; `compact` = tighter padding. */
  variant?: "default" | "compact";
  /** Render only the QR body, without a Dialog of its own. Hosts that already
   *  provide a dialog (and its close button) use this so one surface owns
   *  dismissal; an inner dialog with a no-op callback would trap the user. */
  embedded?: boolean;
}

export function QrModal({
  open,
  onOpenChange,
  title,
  description,
  amount,
  recipient,
  qrPayload,
  bankInfo,
  footer,
  paymentLinks,
  qrSaveLabel,
  variant = "default",
  embedded = false,
}: QrModalProps) {
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (!qrPayload) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setQrDataUrl(null);
      return;
    }
    // The QR has to stay high-contrast (dark modules on a light ground) or
    // scanners cannot read it. `--foreground` / `--background` are the
    // semantic pair for exactly that, but the `qrcode` library rasterises
    // the colour itself and cannot parse `var()`, so the tokens are read
    // out of the cascade, flattened, and ordered dark-first.
    const pair = resolveHighContrastPair("--foreground", "--background");
    QRCode.toDataURL(qrPayload, {
      width: 400,
      margin: 2,
      // When the tokens cannot be read the library's own defaults apply —
      // black modules on a white ground, which is still a scannable QR.
      ...(pair ? { color: { dark: pair.dark, light: pair.light } } : {}),
    })
      .then((dataUrl) => {
        if (!cancelled) setQrDataUrl(dataUrl);
      })
      .catch((error) => {
        if (!cancelled) {
          setQrDataUrl(null);
          console.error(error);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [qrPayload]);

  const isCompact = variant === "compact";
  const showAmount = amount !== null && amount !== undefined;
  const hasBankInfo =
    !!bankInfo &&
    (!!bankInfo.bankName ||
      !!bankInfo.accountNumber ||
      !!bankInfo.accountHolder);

  const body = (
        <div
          className={cn(
            "flex w-full flex-col items-center overflow-y-auto overscroll-contain",
            "max-h-[calc(100dvh-2rem)]",
            isCompact ? "p-4 space-y-3" : "p-5 space-y-4",
          )}
        >
          {/* Header */}
          <div className="w-full flex items-center justify-between">
            <h2
              className={cn(
                "font-black tracking-tight text-foreground",
                isCompact ? "text-xl" : "text-2xl",
              )}
            >
              {title}
            </h2>
            {!embedded && (
              <button
                type="button"
                onClick={() => onOpenChange?.(false)}
                className="h-8 w-8 rounded-full bg-muted flex items-center justify-center hover:bg-muted/80 transition-colors"
                aria-label="Close"
              >
                <X className="h-4 w-4 text-muted-foreground" />
              </button>
            )}
          </div>

          {/* Description + Amount */}
          {(description || showAmount) && (
            <div className="w-full text-center space-y-1">
              {description && (
                <p className="text-sm text-muted-foreground font-medium">
                  {description}
                </p>
              )}
              {showAmount && (
                <p
                  className={cn(
                    "font-black text-primary",
                    isCompact ? "text-2xl" : "text-3xl",
                  )}
                >
                  {formatVnd(amount as number)}
                </p>
              )}
            </div>
          )}

          {/* Recipient */}
          {recipient && (
            <div className="w-full text-center space-y-0.5">
              <p className="text-base font-bold">{recipient.name}</p>
              {recipient.subtitle && (
                <p className="text-xs text-muted-foreground">
                  {recipient.subtitle}
                </p>
              )}
            </div>
          )}

          {/* QR Code */}
          <div className="relative group">
            <div className="absolute -inset-4 bg-gradient-to-tr from-primary/20 via-primary/5 to-primary/20 rounded-[3rem] blur-2xl group-hover:opacity-100 opacity-50 transition-opacity" />
            <div className="relative rounded-lg">
              {qrDataUrl ? (
                <Image
                  src={qrDataUrl}
                  alt="QR Code"
                  width={300}
                  height={300}
                  className="rounded-xl"
                  unoptimized
                />
              ) : (
                <div className="flex aspect-square w-full max-w-[300px] items-center justify-center bg-muted rounded-xl">
                  <p className="text-xs text-muted-foreground">No QR</p>
                </div>
              )}
            </div>
          </div>

          {qrSaveLabel && qrDataUrl ? (
            <button
              type="button"
              onClick={() =>
                void saveQrImage(
                  qrDataUrl,
                  `courtpay-qr-${amount ?? "payment"}.png`,
                  title,
                )
              }
              className="flex h-10 w-full items-center justify-center gap-2 rounded-xl border border-border bg-background text-sm font-semibold text-foreground"
            >
              <Download className="h-4 w-4" />
              {qrSaveLabel}
            </button>
          ) : null}

          {/* Bank Info */}
          {hasBankInfo && (
            <div className="w-full p-4 rounded-2xl bg-muted/50 space-y-2">
              <div className="flex items-center gap-2 mb-2">
                <Landmark className="h-4 w-4 text-primary" />
 <span className="text-xs font-medium text-muted-foreground">
                  Bank Info
                </span>
              </div>
              {bankInfo!.accountHolder && (
                <p className="text-sm font-medium">
                  {bankInfo!.accountHolder}
                </p>
              )}
              {bankInfo!.accountNumber && (
                <p className="text-sm text-muted-foreground font-mono">
                  {bankInfo!.accountNumber}
                </p>
              )}
              {bankInfo!.bankName && (
                <p className="text-xs text-muted-foreground">
                  {bankInfo!.bankName}
                </p>
              )}
            </div>
          )}

          {/* Footer slot */}
          {paymentLinks && <div className="w-full">{paymentLinks}</div>}

          {footer && <div className="w-full">{footer}</div>}
        </div>
  );

  if (embedded) return body;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showCloseButton={false}
        className={cn(
          // The dialog is centered with the page scroll locked, so tall
          // content (QR + bank info + payment links + actions) would be
          // clipped on short phones. Cap it to the viewport and let the
          // inner column scroll instead.
          "p-0 overflow-hidden max-h-[calc(100dvh-2rem)]",
        )}
      >
        {body}
      </DialogContent>
    </Dialog>
  );
}
