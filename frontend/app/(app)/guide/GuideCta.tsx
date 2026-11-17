"use client";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { ChevronRight, MessageSquare } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { useCurrentTenant } from "@/lib/hooks/use-current-tenant";
import { useLocale } from "@/components/members/context/locale-context";

const Mermaid = dynamic(
  () => import("@/components/Mermaid").then((m) => m.Mermaid),
  {
    ssr: false,
    loading: () => (
      <div className="flex justify-center rounded-xl border border-border bg-card p-8">
        <div className="h-24 w-24 animate-pulse rounded bg-muted" />
      </div>
    ),
  },
);

export function GuideCta() {
  const { t } = useLocale();
  const router = useRouter();
  const { tenantId } = useCurrentTenant();

  const openAssistant = () => {
    router.push(tenantId ? `/t/${tenantId}/chat` : "/t/new");
  };

  return (
    <div className="border-t border-border pt-8">
      <div className="grid items-center gap-8 md:grid-cols-2">
        <div className="space-y-6">
          <h2 className="text-xl font-semibold tracking-tight text-foreground">
            {t("guide.cta.title")}
          </h2>
          <p className="text-sm text-muted-foreground">{t("guide.cta.desc")}</p>
          <Button
            type="button"
            onClick={openAssistant}
            className="group h-10 rounded-lg px-5"
          >
            <span>{t("guide.cta.open")}</span>
            <ChevronRight
              className="h-4 w-4 transition-transform group-hover:translate-x-1"
              aria-hidden="true"
            />
          </Button>
        </div>
        <div className="relative">
          <Mermaid
            chart={`
graph TD
    A[Activity Occurs] --> B[Create Cash Out]
    B --> C{Choose Split Type}

    C -- Equal --> D[Split evenly]
    C -- Custom --> E[Manual amounts]
    C -- Percentage --> F[By % share]

    D & E & F --> G[Select Payer]
    G --> H[Close Expense]

    H -- Payer --> I[Balance +]
    H -- Participants --> J[Balance -]

    I & J --> K[Negative Balance?]

    K -- Yes --> L[Member Tops Up]
    L --> M[Verification]
    M --> N[Balance +]

    K -- No --> O[Healthy Standing]
    N & O --> P[Settled]
             `}
          />
          <div className="absolute -bottom-4 -right-4 hidden max-w-[200px] rounded-lg border border-border bg-card p-3 shadow-sm sm:block">
            <div className="mb-2 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-signal-info" />
              <span className="text-xs font-medium text-muted-foreground">
                {t("guide.expert.title")}
              </span>
            </div>
            <p className="text-[11px] leading-tight text-muted-foreground">
              {t("guide.expert.desc")}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
