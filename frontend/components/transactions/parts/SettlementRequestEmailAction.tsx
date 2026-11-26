"use client";

import { useState } from "react";
import { Loader2, Mail } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import { settlementApi } from "@/lib/api";
import type { Translate } from "./translate";

/**
 * "Email the debtor the QR" — an explicit human action, never automatic.
 *
 * The address comes from the batch response and already reflects the
 * notification policy: ghosts and members who turned email off have no
 * deliverable address, so the control explains why instead of offering a
 * button the backend would refuse.
 */
export interface SettlementRequestEmailActionProps {
  tenantId: string;
  batchId: string;
  /** The debtor's deliverable address, or null when none exists. */
  debtorEmail: string | null;
  /** Why it is missing (`no_account`, `no_email`, `opted_out`, `email_disabled`). */
  reason?: string | null;
  t: Translate;
  /** Called after the outbox row is queued (not delivered). */
  onSent?: () => void;
}

const REASON_KEYS: Record<string, string> = {
  no_account: "settlement.request.reason.noAccount",
  no_email: "settlement.request.reason.noEmail",
  opted_out: "settlement.request.reason.optedOut",
  email_disabled: "settlement.request.reason.emailDisabled",
};

/** Read `code` structurally: a class identity check breaks across bundles. */
function errorCode(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null) return undefined;
  const code = (error as { code?: unknown }).code;
  return typeof code === "string" ? code : undefined;
}

function failureMessage(error: unknown, t: Translate): string {
  const code = errorCode(error);
  switch (code) {
    case "payment_request_too_soon":
      return t("settlement.request.rateLimited");
    case "no_bank_details":
      return t("settlement.request.noBank");
    case "email_not_configured":
      return t("settlement.request.emailDisabled");
    case "email_not_deliverable":
      return t("settlement.request.notDeliverable");
    default:
      return t("settlement.request.failed");
  }
}

export function SettlementRequestEmailAction({
  tenantId,
  batchId,
  debtorEmail,
  reason,
  t,
  onSent,
}: SettlementRequestEmailActionProps) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const disabled = !debtorEmail || sending;

  async function send() {
    if (!debtorEmail) return;
    setSending(true);
    setError(null);
    try {
      const result = await settlementApi.requestPayment(tenantId, batchId);
      toast.success(
        t("settlement.request.sent", { email: result.email ?? debtorEmail }),
      );
      onSent?.();
    } catch (failure) {
      const message = failureMessage(failure, t);
      // Inline as well as a toast: the reason ("already sent", "opt-out")
      // is actionable, and a toast can vanish before it is read.
      setError(message);
      toast.error(message);
    } finally {
      setSending(false);
    }
  }

  const hint = debtorEmail
    ? null
    : t(REASON_KEYS[reason ?? ""] ?? "settlement.request.reason.noEmail");

  return (
    <div className="w-full space-y-1.5" data-testid="settlement-request-email">
      <Button
        type="button"
        variant="outline"
        className="h-11 w-full rounded-xl font-semibold"
        disabled={disabled}
        onClick={send}
      >
        {sending ? (
          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
        ) : (
          <Mail className="mr-2 h-4 w-4" />
        )}
        {t("settlement.request.action")}
      </Button>
      {error ? (
        <p role="alert" className="text-xs text-destructive px-1">
          {error}
        </p>
      ) : null}
      {hint ? (
        <p className="text-xs text-muted-foreground px-1">{hint}</p>
      ) : null}
    </div>
  );
}
