"use client";

import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";

/**
 * Shown when the stored session could not be *checked* (API down, offline,
 * timeout). The tokens are still on the device: retrying is correct, asking
 * for a password is not.
 */
export function SessionUnavailable({ onRetry }: { onRetry: () => void }) {
  const { t } = useLocale();

  return (
    <div className="flex flex-col items-center gap-3 px-4 text-center">
      <h2 className="text-lg font-bold text-foreground">
        {t("app.error.title")}
      </h2>
      <p className="max-w-sm text-sm text-muted-foreground">
        {t("app.error.sessionUnavailable")}
      </p>
      <Button type="button" onClick={onRetry}>
        {t("app.error.retry")}
      </Button>
    </div>
  );
}
