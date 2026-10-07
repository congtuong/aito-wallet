"use client";

import { Suspense, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { ChevronRight, Loader2, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { clearShareToken, getShareToken } from "@/lib/share-token";
import { useLocale } from "@/lib/locale-context";

function ShareLandingInner() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();

  // Resolve the stored share token lazily on mount. The share landing is
  // tenant-scoped (`/t/[tenantId]/share`), so `tenantId` is stable for
  // the lifetime of this page — no need to re-run on every render.
  const [hasToken] = useState<boolean>(() => {
    const token = getShareToken(tenantId);
    if (token === null) {
      clearShareToken(tenantId);
    }
    return token !== null;
  });
  // Tenant name comes from the admin's copy-link button (?name=…). If the
  // recipient tampered or the link was hand-edited, fall back to a generic
  // label. The brand panel is purely informational — a wrong label is
  // acceptable for a marketing surface.
  const tenantName = searchParams.get("name") ?? t("share.tenantFallback");

  if (!hasToken) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-6">
        <EmptyState
          icon={<Lock className="h-10 w-10" />}
          title={t("share.missingLink")}
          body={t("share.missingLinkDesc")}
          primaryCta={{
            label: t("share.missingLinkCta"),
            href: "/",
          }}
        />
      </div>
    );
  }

  const handleJoin = () => {
    const shareToken = getShareToken(tenantId);
    if (!shareToken) {
      toast.error(t("share.missingLinkDesc"));
      return;
    }
    // Send the recipient to the generic /register page. The register
    // endpoint reads share_token + tenant_id from query and runs the
    // atomic register+join on the backend; on success the user lands
    // on /t/<id>/telegram-link so they can link their Telegram before
    // seeing the dashboard. KISS: no tenant-aware join page; the
    // brand panel here already does the framing.
    const search = new URLSearchParams({
      share_token: shareToken,
      tenant_id: tenantId,
    });
    if (tenantName && tenantName !== t("share.tenantFallback")) {
      search.set("name", tenantName);
    }
    router.push(`/register?${search.toString()}`);
  };

  return (
    <div className="min-h-screen bg-background selection:bg-primary/10">
      <div className="grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] min-h-screen">
        <aside className="relative bg-primary/5 border-b lg:border-b-0 lg:border-r border-primary/10 px-6 py-8 lg:px-12 lg:py-16 flex flex-col justify-between gap-10">
          <div>
            <p className="inline-block px-3 py-1 rounded-full bg-primary/10 border border-primary/15 text-[11px] font-bold tracking-[0.18em] uppercase text-primary">
              {t("share.badmintonManagement")}
            </p>
            <h1 className="mt-6 text-4xl lg:text-6xl font-serif font-black tracking-tighter leading-[0.95]">
              {t("share.title")}
            </h1>
            <p className="mt-4 text-muted-foreground text-base lg:text-lg max-w-md leading-relaxed">
              {t("share.subtitle")}
            </p>
          </div>
          <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground truncate">
            {tenantName}
          </p>
        </aside>

        <main className="px-6 py-8 lg:px-12 lg:py-16 flex items-start lg:items-center justify-center">
          <div className="w-full max-w-md">
            <Card className="border-primary/10 shadow-lg shadow-primary/[0.02] bg-card/80 backdrop-blur-xl rounded-3xl overflow-hidden">
              <CardContent className="p-6 lg:p-8 space-y-6">
                <div className="space-y-1">
                  <p className="text-[11px] uppercase tracking-[0.18em] font-bold text-muted-foreground">
                    {t("share.eyebrow")}
                  </p>
                  <h2 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter">
                    {t("share.heading")}
                  </h2>
                  <p className="text-sm text-muted-foreground leading-relaxed">
                    {t("share.body")}
                  </p>
                </div>

                <Button
                  type="button"
                  variant="primary-glow"
                  className="w-full h-14 text-base font-bold rounded-xl"
                  onClick={handleJoin}
                >
                  {t("share.cta")}
                  <ChevronRight className="ml-2 h-5 w-5" />
                </Button>

                <p className="text-center text-xs text-muted-foreground/80">
                  {t("share.legal")}
                </p>
              </CardContent>
            </Card>
          </div>
        </main>
      </div>
    </div>
  );
}

export default function TenantSharePage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center min-h-screen bg-background">
          <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        </div>
      }
    >
      <ShareLandingInner />
    </Suspense>
  );
}
