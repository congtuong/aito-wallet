"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { Check, ChevronRight, Loader2, Lock } from "lucide-react";
import { Button, buttonVariants } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { PinInput } from "@/components/settings/ui/pin-input";
import { InvitationShell } from "@/components/share/parts/InvitationShell";
import { cn } from "@/components/parts/helpers/utils";
import { useAuth } from "@/components/cash-out/context/auth";
import { tenantApi } from "@/components/settings/api/tenant";
import { ApiError, memberApi } from "@/lib/api";
import {
  clearShareToken,
  getShareToken,
  captureShareTokenFromUrl,
} from "@/lib/helpers/share-token";
import { useLocale } from "@/components/members/context/locale-context";
import { isStaffRole } from "@/lib/helpers/roles";
import type { MemberMeResponse } from "@/components/members/types/member";

function ShareLandingInner() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();
  // Phase 09 — adaptive CTA. A visitor who already belongs to the group
  // the link points at goes straight to their dashboard instead of
  // forcing a register re-run.
  const { user, hasCheckedSession } = useAuth();
  const [isJoining, setIsJoining] = useState(false);
  // Some groups ask for an invite PIN before they let anyone in. The
  // backend says so; the field appears then.
  const [needsPin, setNeedsPin] = useState(false);
  const [pin, setPin] = useState("");

  // Being signed in is not the same as being a member of THIS group. A
  // visitor with an account who scans the link to a group they have not
  // joined must be able to join it — so the landing asks which groups
  // they are in, rather than assuming the last one they visited.
  const [isMember, setIsMember] = useState(false);
  useEffect(() => {
    if (user == null) {
      setIsMember(false);
      return;
    }
    let cancelled = false;
    void tenantApi
      .list()
      .then((tenants) => {
        if (!cancelled) {
          setIsMember(tenants.some((t) => t.id === tenantId));
        }
      })
      .catch(() => {
        if (!cancelled) setIsMember(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, tenantId]);
  const isReturningMember = isMember;

  // Members and ghosts use the share-page portal; staff use the management
  // app. Resolve the role only for a signed-in member of this tenant.
  const [membership, setMembership] = useState<MemberMeResponse | null>(null);
  const [membershipLoading, setMembershipLoading] = useState(false);
  useEffect(() => {
    if (!user || !isMember) {
      setMembership(null);
      setMembershipLoading(false);
      return;
    }
    let cancelled = false;
    setMembershipLoading(true);
    memberApi
      .me(tenantId)
      .then((result) => {
        if (!cancelled) setMembership(result);
      })
      .catch(() => {
        if (!cancelled) setMembership(null);
      })
      .finally(() => {
        if (!cancelled) setMembershipLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, isMember, tenantId]);

  const isPortalMember = Boolean(
    membership &&
    (membership.role === "member" || membership.role === "guest") &&
    !isStaffRole(membership.role),
  );

  // Resolve the client-only inputs after mount.
  //
  // The share token lives in the URL, localStorage, or a cookie, and the
  // auth session lives in localStorage — neither is visible to the server.
  // Reading them during the first render made the server emit the
  // "missing link" card while the client emitted the invitation, React
  // abandoned hydration, and every button on the page went dead. So the
  // first render is a neutral placeholder on both sides; this effect
  // resolves the token and the display name, then the landing renders.
  //
  // `captureShareTokenFromUrl` mirrors the URL token to storage (and the
  // cookie) without stripping it from the address bar, so back / refresh /
  // bookmark keep working.
  const [shareToken, setShareToken] = useState<string | null>(null);
  const [tokenReady, setTokenReady] = useState(false);
  const [tenantName, setTenantName] = useState<string | null>(null);
  // Depend on the two query values, not the `searchParams` object: the
  // router returns a fresh object per render, which would re-run the
  // effect forever and re-consume the token.
  const queryToken = searchParams.get("share_token");
  const queryName = searchParams.get("name");

  useEffect(() => {
    setTokenReady(false);
    setTenantName(queryName);

    const captured = captureShareTokenFromUrl(tenantId, queryToken);
    const token = captured ?? getShareToken(tenantId) ?? null;
    if (token === null) {
      clearShareToken(tenantId);
    }
    setShareToken(token);
    setTokenReady(true);
  }, [tenantId, queryToken, queryName]);

  const hasToken = shareToken !== null;
  // Tenant name comes from the admin's copy-link button (?name=…). If the
  // recipient tampered or the link was hand-edited, fall back to a generic
  // label — the group identity is informational.
  const displayName = tenantName ?? t("share.tenantFallback");

  // Portal members always land on the persistent `/share/overview` layout,
  // so every tab shares one shell (no remount/flicker between views).
  useEffect(() => {
    if (isPortalMember && membership) {
      router.replace(`/t/${tenantId}/share/overview`);
    }
  }, [isPortalMember, membership, router, tenantId]);

  // Neither the token nor the auth session is readable on the server, so
  // hold the neutral placeholder until both have resolved on the client.
  // This is also what keeps the server HTML and the first client render
  // identical — the previous eager read broke hydration.
  if (!tokenReady || !hasCheckedSession) {
    return (
      <InvitationShell minimal>
        <div className="duo-glass flex items-center justify-center rounded-2xl py-16">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      </InvitationShell>
    );
  }

  if (user && isMember && membershipLoading) {
    return (
      <InvitationShell minimal>
        <div className="duo-glass flex items-center justify-center rounded-2xl py-16">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      </InvitationShell>
    );
  }

  if (isPortalMember && membership) {
    return (
      <InvitationShell minimal>
        <div className="duo-glass flex items-center justify-center rounded-2xl py-16">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      </InvitationShell>
    );
  }

  if (!hasToken) {
    return (
      <InvitationShell minimal>
        <div className="duo-glass rounded-2xl p-6 text-center sm:p-7">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-muted text-muted-foreground">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-lg font-bold tracking-tight text-foreground">
            {t("share.missingLink")}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
            {t("share.missingLinkDesc")}
          </p>
          <Link
            href="/"
            className={cn(
              buttonVariants({ variant: "outline" }),
              "mt-5 h-10 w-full",
            )}
          >
            {t("share.missingLinkCta")}
          </Link>
        </div>
      </InvitationShell>
    );
  }

  const handleJoin = async () => {
    if (!shareToken) {
      toast.error(t("share.missingLinkDesc"));
      return;
    }
    // Someone who already has an account cannot register again — the
    // register endpoint creates the account, and theirs exists. They
    // join instead: same link, no new account.
    if (user != null) {
      setIsJoining(true);
      try {
        await tenantApi.join({
          share_token: shareToken,
          tenant_id: tenantId,
          pin: needsPin && pin ? pin : undefined,
        });
        toast.success(t("share.joined"));
        router.push(`/t/${tenantId}/dashboard`);
      } catch (err) {
        if (err instanceof ApiError && err.status === 403) {
          // Their email is not verified yet — the app has a page for that.
          router.push("/verify-email");
          return;
        }
        if (
          err instanceof ApiError &&
          err.status === 400 &&
          err.message === "Already a member"
        ) {
          // Already a member of this group — nothing to do but let them in.
          router.push(`/t/${tenantId}/dashboard`);
          return;
        }
        if (
          err instanceof ApiError &&
          err.status === 400 &&
          err.message === "pin_required"
        ) {
          // The group has an invite PIN — the member has to type it.
          setNeedsPin(true);
          return;
        }
        toast.error(t("share.joinFailed"));
      } finally {
        setIsJoining(false);
      }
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
    if (displayName !== t("share.tenantFallback")) {
      search.set("name", displayName);
    }
    router.push(`/register?${search.toString()}`);
  };

  const handleSignIn = () => {
    // Back to this page after the sign-in — the share context is in the
    // URL, so the join is one click away.
    const next = `${window.location.pathname}${window.location.search}`;
    router.push(`/login?next=${encodeURIComponent(next)}`);
  };

  const handleOpenDashboard = () => {
    router.push(`/t/${tenantId}/dashboard`);
  };

  const handlePinSignIn = () => {
    if (!shareToken) {
      toast.error(t("share.missingLinkDesc"));
      return;
    }
    // PIN path is for existing members (ghost or real-user). Falls
    // through to /share/pin which gates on the same share_token.
    const search = new URLSearchParams({ share_token: shareToken });
    if (displayName !== t("share.tenantFallback")) {
      search.set("name", displayName);
    }
    router.push(`/t/${tenantId}/share/pin?${search.toString()}`);
  };

  return (
    <InvitationShell groupName={displayName}>
      <div className="duo-glass rounded-2xl p-6 sm:p-7">
        <div className="flex flex-col gap-1">
          <h2 className="break-words text-xl font-semibold tracking-tight text-balance text-foreground sm:text-2xl">
            {isReturningMember ? t("share.welcomeBack") : t("share.heading")}
          </h2>
          {isReturningMember ? null : (
            <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
              {t("share.body")}
            </p>
          )}
        </div>

        {needsPin ? (
          <div className="mt-5 space-y-2">
            <Label htmlFor="share-invite-pin">
              {t("share.pin.groupPinLabel")}
            </Label>
            <PinInput
              id="share-invite-pin"
              value={pin}
              onValueChange={setPin}
              placeholder="••••••"
              autoComplete="off"
              className="h-11 w-full font-mono text-center text-lg tracking-[0.4em]"
            />
          </div>
        ) : null}

        {/* The primary action adapts: new visitors join, returning staff
            open the management shell. */}
        <Button
          type="button"
          className="mt-5 h-11 w-full gap-2 rounded-lg text-sm font-semibold"
          onClick={isReturningMember ? handleOpenDashboard : handleJoin}
          disabled={isJoining}
          data-testid={isReturningMember ? "open-dashboard-cta" : "join-cta"}
        >
          {isReturningMember ? t("share.ctaOpen") : t("share.cta")}
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </Button>

        {/* A visitor who is not signed in needs the other two ways in:
            an existing ghost/member signs in with a PIN, an account
            holder uses the ordinary login. */}
        {user == null ? (
          <div className="mt-4 space-y-3">
            <div className="flex items-center gap-3 text-xs font-medium text-muted-foreground">
              <span className="h-px flex-1 bg-border" />
              <span>{t("share.or")}</span>
              <span className="h-px flex-1 bg-border" />
            </div>
            <Button
              type="button"
              variant="secondary"
              className="h-10 w-full text-sm font-medium"
              onClick={handlePinSignIn}
              data-testid="open-pin-cta"
            >
              {t("share.openPin")}
            </Button>
            <button
              type="button"
              className="mx-auto block rounded-sm text-xs font-medium text-muted-foreground underline-offset-4 hover:text-foreground hover:underline focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
              onClick={handleSignIn}
              data-testid="open-login-cta"
            >
              {t("share.openLogin")}
            </button>
          </div>
        ) : null}

        <div className="mt-5 flex items-start gap-2 border-t border-border/60 pt-4 text-[11px] leading-relaxed text-muted-foreground">
          <Check
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary"
            aria-hidden="true"
          />
          <span data-testid="share-saved-hint">{t("share.savedOnDevice")}</span>
        </div>
      </div>

      {isReturningMember ? null : (
        <p className="mt-4 text-center text-xs leading-relaxed text-muted-foreground">
          {t("share.legal")}
        </p>
      )}
    </InvitationShell>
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
