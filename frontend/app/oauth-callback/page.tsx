"use client";

import { Suspense, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/components/cash-out/context/auth";
import { getCookie } from "@/lib/api/http";
import { useLocale } from "@/components/members/context/locale-context";

/**
 * Bridge page that consumes the cookies + query string set by the
 * backend `/api/auth/google/callback` redirect. Persists the session and
 * routes the user into the tenant context (share-flow continuation) or
 * the default tenant list.
 *
 * Lives outside the (auth) and (app) route groups so it doesn't inherit
 * the AppShell; the root layout's providers are all we need.
 */
function OAuthCallbackInner() {
  const router = useRouter();
  const search = useSearchParams();
  const { saveSession } = useAuth();
  const { t } = useLocale();

  useEffect(() => {
    const access = getCookie("token");
    const refresh = getCookie("refresh_token");
    const userId = search.get("user_id");
    const name = search.get("name") ?? "";
    const email = search.get("email") ?? "";
    const tenantId = search.get("tenant_id");
    const memberId = search.get("member_id");

    if (!access || !refresh || !userId) {
      router.replace("/login?error=oauth_failed");
      return;
    }

    let cancelled = false;
    void saveSession({
      access_token: access,
      refresh_token: refresh,
      user_id: userId,
      name,
      email,
      tenant_id: tenantId ?? undefined,
      member_id: memberId ?? undefined,
    })
      .then(() => {
        if (cancelled) return;
        if (tenantId) {
          router.replace(`/t/${tenantId}/telegram-link`);
        } else {
          router.replace("/t/new");
        }
      })
      .catch(() => {
        if (cancelled) return;
        router.replace("/login?error=oauth_failed");
      });

    return () => {
      cancelled = true;
    };
  }, [router, search, saveSession]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="flex flex-col items-center gap-3 text-sm text-muted-foreground">
        <div className="h-8 w-8 rounded-full border-2 border-primary/20 border-t-primary animate-spin" />
        <p>{t("auth.oauth.signingIn")}</p>
      </div>
    </div>
  );
}

export default function OAuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-background">
          <div className="h-8 w-8 rounded-full border-2 border-primary/20 border-t-primary animate-spin" />
        </div>
      }
    >
      <OAuthCallbackInner />
    </Suspense>
  );
}
