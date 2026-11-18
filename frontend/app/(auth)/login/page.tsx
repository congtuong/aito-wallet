"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/components/cash-out/context/auth";
import { SessionUnavailable } from "@/components/auth/SessionUnavailable";
import { ApiError } from "@/lib/api";
import { getAccessToken } from "@/lib/api/http";
import { syncTokenCookie } from "@/lib/session-bootstrap";
import { sessionView } from "@/lib/helpers/session-view";
import { savePendingVerification } from "@/lib/context/storage";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { ContinueWithGoogleButton } from "@/components/auth/ContinueWithGoogleButton";
import { useLocale } from "@/components/members/context/locale-context";
import { safeNextPath } from "@/lib/navigation/safe-next";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { login, user, hasCheckedSession, sessionUnavailable, retrySession } =
    useAuth();
  const session = sessionView({ hasCheckedSession, sessionUnavailable, user });
  const { t } = useLocale();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  // Share-flow context (when redirected from a ghost-PIN login). We forward
  // these to the Google button so OAuth users land on the same merged-tenant
  // state as password users.
  const shareToken = searchParams.get("share_token");
  const tenantId = searchParams.get("tenant_id");
  const hasShareContext = !!shareToken && !!tenantId;

  // `?next=` is the middleware's signature: it could not see a session
  // cookie. A live session may still exist (the cookie can be dropped by the
  // browser, capped by storage policy, or cleared by hand), so the provider
  // gets to settle it first. Asking for a password that is not needed is the
  // bug this closes.
  const nextParam = searchParams.get("next");

  useEffect(() => {
    if (!nextParam || session !== "authenticated") return;
    const next = safeNextPath(nextParam, window.location.origin);
    // The target is a server route gated on the cookie: mirror the token
    // before navigating or the middleware bounces straight back here.
    syncTokenCookie(getAccessToken());
    router.replace(next === "/" ? "/t/new" : next);
  }, [nextParam, session, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email || !password) {
      toast.error(t("auth.validation.emailPasswordRequired"));
      return;
    }

    setIsLoading(true);
    try {
      await login(email, password);
      toast.success(t("auth.success.login"));
      // Honor the ?next= redirect target set by middleware when an
      // unauthenticated user tried to open an (app) page. `safeNextPath`
      // parses it against this origin: a prefix check was bypassable with a
      // backslash (`/\evil.example` normalises to an external origin).
      //
      // With no target, land on the group picker — not the marketing page.
      // The landing view is intentionally heavy (scroll choreography, Lenis,
      // canvas), and a signed-in reader has no use for it.
      const next = safeNextPath(
        searchParams.get("next"),
        window.location.origin,
      );
      router.refresh();
      router.push(next === "/" ? "/t/new" : next);
    } catch (error) {
      // The account exists but the address was never confirmed. Sending
      // the person to the verification step — with the password they just
      // typed — turns a dead end into the next step.
      if (
        error instanceof ApiError &&
        error.status === 403 &&
        error.message === "email_not_verified"
      ) {
        savePendingVerification({ email, password });
        toast.error(t("auth.error.emailNotVerified"));
        router.push(`/verify-email?email=${encodeURIComponent(email)}`);
        return;
      }
      // Confirmed account with no password: it was created by Google
      // sign-in. Sending them to the verification step would be a dead end
      // (there is no code to claim), so keep the form and point at the
      // provider button / the forgot-password flow.
      if (
        error instanceof ApiError &&
        error.status === 403 &&
        error.message === "password_not_set"
      ) {
        toast.error(t("auth.error.passwordNotSet"));
        return;
      }
      const message =
        error instanceof Error ? error.message : t("auth.error.loginFailed");
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  };

  // The check itself failed (API down, offline, timeout). The tokens are
  // still stored, so offer a retry instead of asking for a password.
  if (session === "unavailable") {
    return (
      <div className="p-6 min-h-[420px] flex items-center justify-center">
        <SessionUnavailable onRetry={retrySession} />
      </div>
    );
  }

  // A `?next=` visit is the gate admitting it could not see a session, not a
  // person deciding to sign in. Hold the card while the stored session is
  // settled: the provider either sends us back (no password asked) or, once
  // it is known there is none, the form appears. Rendering the form first is
  // the flash this avoids.
  if (nextParam && session !== "anonymous") {
    return (
      <div className="p-6 min-h-[420px] flex items-center justify-center">
        <Loader2
          className="h-6 w-6 animate-spin text-primary"
          role="status"
          aria-label={t("common.loading")}
        />
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 animate-in fade-in duration-500">
      <div className="text-center space-y-2">
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          {t("auth.title.login")}
        </h1>
        <p className="text-sm text-muted-foreground max-w-sm mx-auto leading-relaxed">
          {t("auth.login.subtitle")}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="email">{t("auth.field.email")}</Label>
          <Input
            id="email"
            type="email"
            placeholder={t("auth.placeholder.email")}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            disabled={isLoading}
            required
            className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
          />
        </div>

        <div className="space-y-2">
          <div className="flex justify-between items-center">
            <Label htmlFor="password">{t("auth.field.password")}</Label>
            <Link
              href="/forgot-password"
              className="text-xs text-primary hover:underline font-medium"
            >
              {t("auth.link.forgotPassword")}
            </Link>
          </div>
          <Input
            id="password"
            type="password"
            placeholder={t("auth.placeholder.password")}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            disabled={isLoading}
            required
            className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
          />
        </div>

        <Button
          type="submit"
          className="w-full h-11 font-bold shadow-lg shadow-primary/10 hover:shadow-primary/20 transition-shadow"
          disabled={isLoading}
        >
          {isLoading ? t("auth.action.loggingIn") : t("auth.action.login")}
        </Button>
      </form>

      <div className="flex items-center gap-3 text-xs font-medium text-muted-foreground">
        <span className="h-px flex-1 bg-border" />
        <span>{t("auth.divider.or")}</span>
        <span className="h-px flex-1 bg-border" />
      </div>

      <ContinueWithGoogleButton
        shareContext={
          hasShareContext
            ? {
                share_token: shareToken ?? undefined,
                tenant_id: tenantId ?? undefined,
              }
            : undefined
        }
      />

      <div className="text-center text-sm">
        <span className="text-muted-foreground">
          {t("auth.link.noAccount")}{" "}
        </span>
        <Link
          href="/register"
          className="text-primary hover:underline font-medium"
        >
          {t("auth.link.registerNow")}
        </Link>
      </div>
    </div>
  );
}
