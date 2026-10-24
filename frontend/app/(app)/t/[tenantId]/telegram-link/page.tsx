"use client";

/**
 * Post-registration page: nudge the new member to link their Telegram
 * before reaching the dashboard. Wraps the existing
 * `LinkTelegramStep` component (deep-link + polling) and exposes a
 * single "Open dashboard" CTA for users who skip the link.
 */
import { Suspense } from "react";
import { useParams, useRouter } from "next/navigation";

import { Button } from "@/components/members/ui/button";
import { LinkTelegramStep } from "@/components/onboarding/LinkTelegramStep";
import { PublicSplitLayout } from "@/components/layouts/PublicSplitLayout";
import { useLocale } from "@/components/members/context/locale-context";

function TelegramLinkInner() {
  const params = useParams();
  const router = useRouter();
  const { t } = useLocale();
  const tenantId = params.tenantId as string;

  function goDashboard() {
    router.push(`/t/${tenantId}/dashboard`);
  }

  return (
    <PublicSplitLayout
      eyebrow={t("telegramLink.eyebrow")}
      heading={t("telegramLink.heading")}
      body={t("telegramLink.body")}
      contentClassName="space-y-6"
    >
      <LinkTelegramStep
        tenantId={tenantId}
        onLinked={goDashboard}
        onSkip={goDashboard}
      />

      <Button
        type="button"
        variant="outline"
        className="w-full"
        onClick={goDashboard}
        data-testid="telegram-link-done"
      >
        {t("telegramLink.done")}
      </Button>
    </PublicSplitLayout>
  );
}

export default function TelegramLinkPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center min-h-screen bg-background">
          <div className="h-8 w-8 rounded-full border-2 border-primary/20 border-t-primary animate-spin" />
        </div>
      }
    >
      <TelegramLinkInner />
    </Suspense>
  );
}
