"use client";

import { Suspense, useState, type FormEvent } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { ChevronRight, Loader2, Lock, KeyRound } from "lucide-react";
import { toast } from "sonner";
import gsap from "gsap";

import { Button } from "@/components/members/ui/button";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { EmptyState } from "@/components/members/ui/empty-state";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { OtpInput } from "@/lib/ui/otp-input";
import { LockoutCountdown } from "@/components/share/LockoutCountdown";
import { PublicSplitLayout } from "@/components/layouts/PublicSplitLayout";
import { ApiError, authApi, setTokens } from "@/lib/api";
import { getShareToken } from "@/lib/helpers/share-token";
import { saveLastTenantId, savePendingClaim } from "@/lib/context/storage";
import { useLocale } from "@/components/members/context/locale-context";
import { useGsapContext } from "@/lib/motion/gsap-context";
import { D, E, PRESETS, STAGGER } from "@/lib/motion/tokens";

// Error → i18n key map. The backend's `_GHOST_LOGIN_STATUS_MAP` is the
// source of truth for these codes.
const ERROR_TOAST_KEY: Record<string, string> = {
  invalid_pin: "share.pin.toast.invalidPin",
  locked: "share.pin.toast.locked",
  rate_limited: "share.pin.toast.rateLimited",
  pin_required: "share.pin.toast.pinRequired",
  archived: "share.pin.toast.archived",
  invalid_share_token: "share.pin.toast.invalidShareToken",
  rate_limiter_unavailable: "share.pin.toast.limiterUnavailable",
};

function SharePinInner() {
  const router = useRouter();
  const params = useParams<{ tenantId: string }>();
  const searchParams = useSearchParams();
  const { t } = useLocale();

  // The PIN page sits behind the same share-token gate as the landing.
  // Prefer the URL (?share_token=…) so the page is shareable as a deep
  // link; fall back to the localStorage mirror set by the landing.
  const tenantId = params.tenantId;
  const urlShareToken = searchParams.get("share_token");
  // Legacy per-member links (``?member_id=…``) are still in group chats.
  // When one is present the identifier field is pre-filled with the
  // member id and the request posts ``member_id`` — unchanged behaviour.
  // Without it the member types the **phone number** they gave the group
  // and the request posts ``phone``.
  const urlMemberId = searchParams.get("member_id");
  const isLegacyLink = urlMemberId != null && urlMemberId !== "";
  const shareToken = urlShareToken ?? getShareToken(tenantId) ?? "";
  const tenantName = searchParams.get("name") ?? t("share.tenantFallback");

  // The phone the member signs in with — the identifier of the unified
  // flow, one link per group. Kept separate from the legacy member id
  // so the legacy link keeps its own identifier field.
  const [phone, setPhone] = useState("");
  const [memberId, setMemberId] = useState(urlMemberId ?? "");
  const [pin, setPin] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [locked, setLocked] = useState(false);
  // Captures the moment the backend returned 423 so the countdown starts
  // from the actual lock event, not from a later re-render. Re-set on
  // every lock transition so a fresh lockout restarts the timer cleanly.
  const [lockedAt, setLockedAt] = useState<number | null>(null);

  // Entrance + per-field stagger + press feedback. All animations are
  // scoped to ``formRef`` via the context helper, so selectors don't
  // leak past the page. Tokens (D, E, STAGGER, PRESETS) come from
  // ``lib/motion`` — no raw durations/easings inline.
  const formRef = useGsapContext<HTMLFormElement>((ctx) => {
    if (!formRef.current) return;
    gsap.from(formRef.current, {
      opacity: 0,
      y: 8,
      duration: D.entrance,
      ease: E.expo,
    });
    gsap.from("[data-pin-field]", {
      opacity: 0,
      y: 12,
      duration: D.base,
      ease: E.expo,
      stagger: STAGGER,
      delay: D.fast,
    });
    ctx.add("press", (target: Element) =>
      gsap.fromTo(target, { scale: 0.96 }, { ...PRESETS.PRESS, scale: 1 }),
    );
  });

  if (!shareToken) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-6">
        <EmptyState
          icon={<Lock className="h-10 w-10" />}
          title={t("share.pin.missingToken.title")}
          body={t("share.pin.missingToken.body")}
          primaryCta={{ label: t("share.missingLinkCta"), href: "/" }}
        />
      </div>
    );
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const typedIdentifier = isLegacyLink ? memberId.trim() : phone.trim();
    if (pin.length !== 6 || !typedIdentifier) return;
    setSubmitting(true);
    try {
      // Legacy per-member link → the identifier IS a member id. Otherwise
      // it is the phone number the member gave the group.
      const result = await authApi.ghostLogin(
        isLegacyLink
          ? { share_token: shareToken, member_id: typedIdentifier, pin }
          : { share_token: shareToken, phone: typedIdentifier, pin },
      );
      // Persist tokens like the password login flow. The page never
      // reads them back — the global AuthProvider picks them up via
      // the ``auth-token-updated`` event.
      setTokens(result.access_token, result.refresh_token);
      // Remember the tenant this guest belongs to: the app shell
      // resolves the active tenant from storage when the URL doesn't
      // carry one, and a dead guest session redirects back to the
      // tenant's share page (see lib/helpers/ghost-session.ts).
      saveLastTenantId(tenantId);
      // A ghost row (no account behind it) has nothing to use in the app
      // yet — the PIN was only a way in. The next step is account
      // creation: the registration joins the member to the group through
      // the share context, and the backend links their ghost row to the
      // new account by phone. A member who already has an account is
      // signing in with their PIN as the alternate auth and goes straight
      // into the app, as before.
      const isGhost = !result.user_id;
      if (isGhost) {
        // The pending claim carries the phone from the sign-in into the
        // registration form. It lives in storage, not the URL — a phone
        // number in the address bar leaks into browser history. The typed
        // number wins; the server's copy is the fallback for the legacy
        // link, where the member never typed one.
        savePendingClaim({
          phone:
            (isLegacyLink ? null : typedIdentifier) ||
            result.member_phone ||
            null,
          name: result.member_name ?? null,
          tenantId,
        });
        toast.success(t("share.pin.toast.onboarding"));
        router.push(
          `/register?share_token=${encodeURIComponent(shareToken)}&tenant_id=${encodeURIComponent(tenantId)}`,
        );
      } else {
        toast.success(t("share.pin.toast.success"));
        router.push(`/t/${tenantId}/dashboard`);
      }
    } catch (error) {
      const message =
        error instanceof ApiError
          ? (ERROR_TOAST_KEY[error.message] ?? error.message)
          : "share.pin.toast.networkError";
      toast.error(t(message));
      if (error instanceof ApiError && error.status === 423) {
        setLocked(true);
        setLockedAt(Date.now());
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PublicSplitLayout
      eyebrow={t("share.badmintonManagement")}
      heading={t("share.title")}
      body={t("share.subtitle")}
      footer={tenantName}
    >
      <Card className="w-full border-border shadow-md bg-card/80 backdrop-blur-xl rounded-lg overflow-hidden">
        <CardContent className="p-4 lg:p-6 space-y-5">
          <div className="space-y-1">
            <p className="text-xs font-medium text-muted-foreground">
              {t("share.pin.eyebrow")}
            </p>
            <h2 className="text-2xl lg:text-3xl font-serif font-black tracking-tighter">
              {isLegacyLink
                ? t("share.pin.legacyHeading")
                : t("share.pin.heading")}
            </h2>
            <p className="text-sm text-muted-foreground leading-relaxed">
              {isLegacyLink ? t("share.pin.legacyBody") : t("share.pin.body")}
            </p>
          </div>

          <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
            {isLegacyLink ? (
              <div className="space-y-2" data-pin-field>
                <Label htmlFor="member_id">
                  {t("share.pin.memberIdLabel")}
                </Label>
                <Input
                  id="member_id"
                  name="member_id"
                  data-testid="pin-member-id"
                  value={memberId}
                  onChange={(e) => setMemberId(e.target.value)}
                  placeholder={t("share.pin.memberIdPlaceholder")}
                  autoComplete="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  disabled={locked || submitting}
                  required
                />
                <p className="text-xs text-muted-foreground">
                  {t("share.pin.legacyLinkHint")}
                </p>
              </div>
            ) : (
              <div className="space-y-2" data-pin-field>
                <Label htmlFor="phone">{t("share.pin.phoneLabel")}</Label>
                <Input
                  id="phone"
                  name="phone"
                  type="tel"
                  inputMode="tel"
                  autoComplete="tel"
                  data-testid="pin-phone"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder={t("share.pin.phonePlaceholder")}
                  autoCapitalize="none"
                  spellCheck={false}
                  disabled={locked || submitting}
                  required
                />
              </div>
            )}

            <div className="space-y-2" data-pin-field>
              <Label htmlFor="pin">{t("share.pin.pinLabel")}</Label>
              <OtpInput
                ariaLabel={t("share.pin.pinLabel")}
                length={6}
                value={pin}
                onChange={setPin}
                disabled={locked || submitting}
                data-testid="pin-input"
                cellClassName={`h-12 sm:h-14 ${locked || submitting ? "opacity-50" : ""}`}
              />
            </div>

            <Button
              type="submit"
              variant="primary-glow"
              className="w-full h-12 gap-2 text-base font-medium rounded-lg"
              data-testid="pin-submit"
              disabled={
                submitting ||
                locked ||
                pin.length !== 6 ||
                !(isLegacyLink ? memberId : phone).trim()
              }
            >
              {submitting ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  {t("share.pin.submitting")}
                </>
              ) : (
                <>
                  <KeyRound className="mr-2 h-5 w-5" />
                  {t("share.pin.submit")}
                  <ChevronRight className="h-5 w-5" aria-hidden="true" />
                </>
              )}
            </Button>
          </form>

          {locked && lockedAt ? (
            <LockoutCountdown
              lockedAt={lockedAt}
              onExpire={() => {
                setLocked(false);
                setLockedAt(null);
              }}
            />
          ) : null}

          <p className="text-center text-xs text-muted-foreground/80">
            {t("share.legal")}
          </p>
        </CardContent>
      </Card>
    </PublicSplitLayout>
  );
}

export default function SharePinPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center min-h-screen bg-background">
          <Loader2 className="h-8 w-8 animate-spin text-primary mb-4" />
        </div>
      }
    >
      <SharePinInner />
    </Suspense>
  );
}
