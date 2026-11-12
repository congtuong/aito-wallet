"use client";

import { Suspense, useEffect, useRef } from "react";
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
/**
 * The backend drops both tokens in cookies because the OAuth callback is a 302
 * and the SPA boots with empty localStorage. Only the refresh copy is a pure
 * handoff: once `saveSession` wrote it to storage it is dead weight, so we
 * expire it. The `token` cookie is the session cookie that `middleware.ts` and
 * `session-bootstrap` rely on — logout clears it via `clearSessionCookies`.
 */
function clearHandoffRefreshCookie() {
  document.cookie = "refresh_token=; Max-Age=0; path=/";
}

export function OAuthCallbackInner() {
  const router = useRouter();
  const search = useSearchParams();
  const { saveSession } = useAuth();
  const { t } = useLocale();

  // Read the handoff once per page load: React StrictMode replays this effect,
  // and the first run may already have expired the refresh cookie by then.
  const handoff = useRef<{
    access: string | null;
    refresh: string | null;
  } | null>(null);
  const { access, refresh } = (handoff.current ??= {
    access: getCookie("token"),
    refresh: getCookie("refresh_token"),
  });

  useEffect(() => {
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
        // The session is persisted; the handoff refresh copy is no longer
        // needed. (`token` stays: middleware and server routes read it.)
        clearHandoffRefreshCookie();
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
