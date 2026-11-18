"use client";

import { useCallback } from "react";

import { useAuth } from "@/components/cash-out/context/auth";
import { userBankAccountApi } from "@/components/settings/api/user-bank-account";
import { enqueuePreferredBankAppSave } from "@/lib/payments/preferred-bank-app-queue";

/**
 * The payer's saved launcher app, and the one-tap save used by the payment
 * dialog.
 *
 * The first app a member picks is remembered automatically, so the bank
 * launcher is prefilled on the next debt without a trip to Profile. Writes go
 * through the per-user queue: the saved default moves only when the server
 * acknowledges it (the local picker stays usable meanwhile), the latest of
 * rapid changes wins, and a failed write is retried once.
 */
export function usePreferredBankApp() {
  const { user, setPreferredBankApp } = useAuth();

  const save = useCallback(
    (appId: string) => {
      if (!appId) return;
      // A guest (PIN session) has no users row to save against, but the
      // choice should still hold for the rest of that session.
      if (user?.is_ghost) {
        setPreferredBankApp(appId);
        return;
      }
      if (!user?.id) return;
      // The picker keeps the local choice; the session default moves only
      // when the server confirms it. Writes are serialized per user so a
      // rapid MB→VCB change cannot land out of order.
      enqueuePreferredBankAppSave(user.id, appId, {
        acked: user.preferred_bank_app ?? null,
        send: (value) => userBankAccountApi.setPreferredBankApp(value),
        onAck: setPreferredBankApp,
      });
    },
    [setPreferredBankApp, user],
  );

  return {
    preferredBankApp: user?.preferred_bank_app ?? null,
    save,
  };
}
