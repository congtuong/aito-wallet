"use client";

import { use, useLayoutEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import { CopilotChat } from "@/components/CopilotChat";
import { CopilotKitBoundary } from "@/components/CopilotKitBoundary";
import { CopilotSessionManager } from "@/components/CopilotSessionManager";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/cash-out/ui/card";
import { History } from "lucide-react";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { useLocale } from "@/components/members/context/locale-context";
import { PageHero } from "@/components/layouts/PageHero";
import { E } from "@/lib/motion/tokens";

export default function ChatPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!containerRef.current) return;
    return whenMotionAllowed(() => {
      gsap.from(containerRef.current!, {
        opacity: 0,
        y: 20,
        duration: 0.5,
        ease: E.quart,
      });
    });
  }, []);

  return (
    <div ref={containerRef} className="space-y-6">
      <PageHero
        title={t("copilot.chat.title")}
        subtitle={t("copilot.chat.subtitle")}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
        <Card className="min-h-[70dvh] border-border/70 bg-card/80 shadow-xl xl:min-h-[720px]">
          <CardContent className="h-full p-6">
            {/* Phones scroll the page: the chat owns a fixed 55dvh column and
                the suggestion cards follow it. From `md` the card owns the
                height and the inner conversation takes the remainder. */}
            <div className="h-auto md:h-[640px] xl:h-[660px]">
              <CopilotKitBoundary
                tenantId={tenantId}
                fallback={
                  <div className="flex h-full items-center justify-center">
                    <Loader2 className="h-6 w-6 animate-spin text-primary" />
                  </div>
                }
              >
                <CopilotChat tenantId={tenantId} variant="page" />
              </CopilotKitBoundary>
            </div>
          </CardContent>
        </Card>

        <Card className="border-border/70 bg-card/50 shadow-sm">
          <CardHeader className="pb-2">
            <CardTitle className="text-base flex items-center gap-2">
              <History className="h-4 w-4" />
              {t("copilot.chat.conversations")}
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0 h-[420px] xl:h-[600px]">
            <CopilotSessionManager tenantId={tenantId} />
          </CardContent>
        </Card>

        <Card className="border-border/70 bg-gradient-to-b from-background to-muted/40 shadow-sm">
          <CardHeader>
            <CardTitle className="text-base">
              {t("copilot.chat.quickUsage")}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm text-muted-foreground">
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              {t("copilot.chat.tip.session")}
            </div>
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              {t("copilot.chat.tip.member")}
            </div>
            <div className="rounded-2xl border border-border/70 bg-background/75 p-4">
              {t("copilot.chat.tip.space")}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
