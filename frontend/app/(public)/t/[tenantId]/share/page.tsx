"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { Check, ChevronRight, Loader2, Lock } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { PinInput } from "@/components/settings/ui/pin-input";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { EmptyState } from "@/components/members/ui/empty-state";
import { PublicSplitLayout } from "@/components/layouts/PublicSplitLayout";
import { useAuth } from "@/components/cash-out/context/auth";
import { tenantApi } from "@/components/settings/api/tenant";
import { ApiError } from "@/lib/api";
import {
  clearShareToken,
  getShareToken,
  captureShareTokenFromUrl,
} from "@/lib/helpers/share-token";
import { useLocale } from "@/components/members/context/locale-context";

function ShareLandingInner() {
  const params = useParams();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();
  // Phase 09 — adaptive CTA. A visitor who already belongs to the group
  // the link points at goes straight to their dashboard instead of
  // forcing a register re-run.
  const { user } = useAuth();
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

  // Resolve the share token once on mount. The share landing is
  // tenant-scoped (`/t/[tenantId]/share`), so `tenantId` is stable for the
  // lifetime of this page — no need to re-run on every render.
  //
  // First-visit recipients arrive with `?share_token=…` in the URL but an
  // empty localStorage; without capturing the URL token the page would
  // show the "missing link" EmptyState and the recipient could never
  // join. `captureShareTokenFromUrl` writes the URL token to storage (and
  // the cookie mirror) without stripping it from the address bar, so back /
  // refresh / bookmark keep working.
  //
  // The token is held in state (not re-read from storage on click) so the
  // "sign in with PIN" button works even when the visitor has no local
  // storage mirror yet — the URL is the source of truth.
  const urlShareToken = searchParams.get("share_token");
  const [shareToken] = useState<string | null>(() => {
    const captured = captureShareTokenFromUrl(tenantId, urlShareToken);
    if (captured !== null) return captured;
    const token = getShareToken(tenantId);
    if (token === null) {
      clearShareToken(tenantId);
    }
    return token;
  });
  const hasToken = shareToken !== null;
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
    if (tenantName && tenantName !== t("share.tenantFallback")) {
      search.set("name", tenantName);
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
    if (tenantName && tenantName !== t("share.tenantFallback")) {
      search.set("name", tenantName);
    }
    router.push(`/t/${tenantId}/share/pin?${search.toString()}`);
  };

  return (
    <PublicSplitLayout
      eyebrow={t("share.badmintonManagement")}
      heading={t("share.title")}
      body={t("share.subtitle")}
      footer={tenantName}
    >
      <Card className="border-border shadow-md bg-card/80 backdrop-blur-xl rounded-lg overflow-hidden">
        <CardContent className="p-4 lg:p-6 space-y-5">
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("share.eyebrow")}
            </p>
            <h2 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter">
              {t("share.heading")}
            </h2>
            <p className="text-sm text-muted-foreground leading-relaxed">
              {t("share.body")}
            </p>
          </div>

          {needsPin ? (
            <div className="space-y-2">
              <Label htmlFor="share-invite-pin">
                {t("share.pin.groupPinLabel")}
              </Label>
              <PinInput
                id="share-invite-pin"
                value={pin}
                onValueChange={setPin}
                placeholder="••••••"
                autoComplete="off"
                className="h-12 w-full max-w-[260px] font-mono text-center text-xl tracking-[0.45em] sm:flex-1"
              />
            </div>
          ) : null}

          {/* Phase 09: primary CTA adapts. New visitors get the join flow;
              returning members land straight on their dashboard. */}
          <Button
            type="button"
            variant="primary-glow"
            className="w-full h-12 gap-2 text-base font-medium rounded-lg"
            onClick={isReturningMember ? handleOpenDashboard : handleJoin}
            disabled={isJoining}
            data-testid={isReturningMember ? "open-dashboard-cta" : "join-cta"}
          >
            {isReturningMember ? t("share.ctaOpen") : t("share.cta")}
            <ChevronRight className="h-5 w-5" aria-hidden="true" />
          </Button>

          {/* The sign-in paths are for a visitor who is not signed in.
              A signed-in member goes to their dashboard; a signed-in
              visitor who does not belong to this group has no PIN here
              and no use for the sign-in link — they join, above. */}
          {user == null ? (
            <>
              <Button
                type="button"
                variant="ghost"
                className="w-full h-11 text-sm font-medium rounded-xl"
                onClick={handlePinSignIn}
                data-testid="open-pin-cta"
              >
                {t("share.openPin")}
              </Button>
              {/* Someone who already has an account and no PIN has
                  neither path above: the register endpoint cannot join
                  them, and the PIN page has no PIN to check. Give them
                  the ordinary way in — and bring them back here. */}
              <Button
                type="button"
                variant="ghost"
                className="w-full h-11 text-sm font-medium rounded-xl"
                onClick={handleSignIn}
                data-testid="open-login-cta"
              >
                {t("share.openLogin")}
              </Button>
            </>
          ) : null}

          <div className="flex items-center gap-1.5 text-[11px] text-muted-foreground/80 justify-center">
            <Check className="h-3 w-3 text-primary" />
            <span data-testid="share-saved-hint">
              {t("share.savedOnDevice")}
            </span>
          </div>

          <p className="text-center text-xs text-muted-foreground/80">
            {t("share.legal")}
          </p>
        </CardContent>
      </Card>
    </PublicSplitLayout>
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
