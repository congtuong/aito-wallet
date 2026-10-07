"use client";

/**
 * Post-registration page: nudge the new member to link their Telegram
 * before reaching the dashboard. Wraps the existing
 * `LinkTelegramStep` component (deep-link + polling) and exposes a
 * single "Open dashboard" CTA for users who skip the link.
 */
import { Suspense } from "react";
import { useParams, useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { LinkTelegramStep } from "@/components/onboarding/LinkTelegramStep";
import { useLocale } from "@/lib/locale-context";

function TelegramLinkInner() {
  const params = useParams();
  const router = useRouter();
  const { t } = useLocale();
  const tenantId = params.tenantId as string;

  function goDashboard() {
    router.push(`/t/${tenantId}/dashboard`);
  }

  return (
    <div className="min-h-screen bg-background selection:bg-primary/10">
      <div className="grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] min-h-screen">
        <aside className="relative bg-primary/5 border-b lg:border-b-0 lg:border-r border-primary/10 px-6 py-8 lg:px-12 lg:py-16 flex flex-col justify-between gap-10">
          <div>
            <p className="inline-block px-3 py-1 rounded-full bg-primary/10 border border-primary/15 text-[11px] font-bold tracking-[0.18em] uppercase text-primary">
              {t("telegramLink.eyebrow")}
            </p>
            <h1 className="mt-6 text-4xl lg:text-6xl font-serif font-black tracking-tighter leading-[0.95]">
              {t("telegramLink.heading")}
            </h1>
            <p className="mt-4 text-muted-foreground text-base lg:text-lg max-w-md leading-relaxed">
              {t("telegramLink.body")}
            </p>
          </div>
        </aside>

        <main className="px-6 py-8 lg:px-12 lg:py-16 flex items-start lg:items-center justify-center">
          <div className="w-full max-w-md space-y-6">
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
          </div>
        </main>
      </div>
    </div>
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
