"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/components/cash-out/context/auth";
import { ApiError, getAccessToken } from "@/lib/api";
import {
  clearPendingClaim,
  getPendingClaim,
  type PendingClaim,
} from "@/lib/context/storage";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { OtpInput } from "@/lib/ui/otp-input";
import { ContinueWithGoogleButton } from "@/components/auth/ContinueWithGoogleButton";
import { useLocale } from "@/components/members/context/locale-context";
import { toast } from "sonner";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E } from "@/lib/motion/tokens";

/**
 * Register page — 2-step wizard:
 *  1. Form: collect name/email/password (and optional PIN for the share path),
 *     call `sendCode` to email a 6-digit code.
 *  2. Code: six single-digit boxes auto-fill like a textarea. When all 6
 *     digits are entered we call `verifyCode`. On success branch by
 *     `tenant_id + member_id` (share flow → /t/<id>/telegram-link) else
 *     `/t/new`. Wrong code clears the boxes; expired code re-sends.
 */
const CODE_LENGTH = 6;
const RESEND_COOLDOWN_SEC = 60;

/** What a failed send-code request means for the wizard. */
type DispatchFailure = "email_taken" | "dispatch_failed" | "rate_limited" | "other";

function classifyDispatchFailure(
  status: number,
  message: string,
): DispatchFailure {
  if (status === 409 && message === "email_taken") return "email_taken";
  if (status === 503 || message === "email_dispatch_failed") {
    return "dispatch_failed";
  }
  if (status === 429) return "rate_limited";
  return "other";
}

function RegisterPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { sendCode, verifyCode } = useAuth();
  const { t } = useLocale();

  const shareToken = searchParams.get("share_token");
  const tenantId = searchParams.get("tenant_id");
  const hasShareContext = !!shareToken && !!tenantId;

  const [step, setStep] = useState<"form" | "code">("form");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [pin, setPin] = useState("");
  // A group PIN is a join gate, not a field the account needs at signup.
  // Hide it unless the backend explicitly says this group requires one;
  // the member can set their own portal PIN after signing in.
  const [showPin, setShowPin] = useState(false);
  const [code, setCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  // The member who signed in with a PIN is waiting here to create an
  // account. The phone they signed in with is the key the backend links
  // their ghost row by, so it is prefilled — the account must carry the
  // same number or the merge does not happen.
  const [pendingClaim, setPendingClaim] = useState<PendingClaim | null>(null);
  // The email already has an account — the form cannot create a second
  // one, so it says so and offers the way in.
  const [emailTaken, setEmailTaken] = useState(false);
  // The number the account has to carry for the merge to happen. Null
  // when the member signed in through a legacy link and the row has no
  // phone on file — nothing to merge against, so the field stays optional.
  const claimPhone = pendingClaim?.phone || "";

  const stepRef = useRef<HTMLDivElement | null>(null);

  // Prefill from the pending claim: a member who signed in with a PIN
  // lands here to create an account, and the account must carry the same
  // phone they signed in with — the backend links their ghost row to the
  // new account by that number.
  useEffect(() => {
    // The claim only belongs to the group the member signed in against —
    // it must never leak into an unrelated signup.
    if (!hasShareContext) return;
    const claim = getPendingClaim();
    if (!claim) return;
    if (claim.tenantId && claim.tenantId !== tenantId) {
      clearPendingClaim();
      return;
    }
    setPendingClaim(claim);
    setPhone((current) => current || claim.phone || "");
    setName((current) => current || claim.name || "");
  }, [hasShareContext, tenantId]);

  // Animate the active step container on every step change: form ↔ code.
  useEffect(() => {
    if (!stepRef.current) return;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          stepRef.current,
          { autoAlpha: 0, y: 16 },
          { autoAlpha: 1, y: 0, duration: D.base, ease: E.expo },
        );
      });
      return () => ctx.revert();
    });
  }, [step]);

  // Tick down the resend cooldown once per second.
  useEffect(() => {
    if (resendCooldown <= 0) return;
    const id = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(id);
  }, [resendCooldown]);

  // Auto-submit step 2 when the code is fully entered.
  useEffect(() => {
    if (step !== "code") return;
    if (code.length !== CODE_LENGTH) return;
    if (isSubmitting) return;
    void handleVerify();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code, step]);

  const handleStep1 = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !email || !password || !confirmPassword) {
      toast.error(t("auth.validation.requiredFields"));
      return;
    }
    if (password.length < 6) {
      toast.error(t("auth.validation.passwordMin"));
      return;
    }
    if (password !== confirmPassword) {
      toast.error(t("auth.validation.passwordsMustMatch"));
      return;
    }
    if (showPin && pin && pin.length !== 6) {
      toast.error(t("auth.error.pinRequired"));
      return;
    }
    setIsSubmitting(true);
    try {
      const dispatched = await sendCode({ email, name });
      // "Queued" is the only state that earns the next step: a false here
      // means the broker refused the job, so no code will ever arrive.
      if (dispatched && dispatched.email_sent === false) {
        toast.error(t("auth.error.emailDispatchFailed"));
        return;
      }
      setResendCooldown(RESEND_COOLDOWN_SEC);
      setStep("code");
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message = error instanceof Error ? error.message : "";
      switch (classifyDispatchFailure(status, message)) {
        case "email_taken":
          // The account exists. Stay on step 1 with the sign-in path
          // instead of showing a code field that cannot be satisfied.
          setEmailTaken(true);
          toast.error(t("auth.error.emailTaken"));
          break;
        case "dispatch_failed":
          toast.error(t("auth.error.emailDispatchFailed"));
          break;
        case "rate_limited":
          toast.error(t("auth.verify.tooManyRequests"));
          break;
        default:
          toast.error(message || t("auth.error.registerFailed"));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleVerify = async () => {
    if (code.length !== CODE_LENGTH) return;
    setIsSubmitting(true);
    try {
      const response = await verifyCode({
        email,
        code,
        password,
        confirm_password: password,
        name,
        phone: phone || undefined,
        share_token: shareToken ?? undefined,
        tenant_id: tenantId ?? undefined,
        pin: pin || undefined,
        // The token the PIN sign-in minted. It proves the caller is the
        // member the portal identified, so the backend hands that
        // member's row over to this account — including a row with no
        // phone on file, which the phone match cannot find.
        ghost_token: pendingClaim ? (getAccessToken() ?? undefined) : undefined,
      });
      toast.success(t("auth.success.register"));
      // The account exists now and the ghost row is linked to it — the
      // pending claim has done its job.
      clearPendingClaim();
      router.refresh();
      if (shareToken && tenantId && response.tenant_id && response.member_id) {
        router.push(`/t/${response.tenant_id}/telegram-link`);
      } else {
        router.push("/t/new");
      }
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message =
        error instanceof Error ? error.message : t("auth.error.registerFailed");
      if (status === 400 && message === "pin_required") {
        setShowPin(true);
        setStep("form");
        toast.info(t("auth.error.pinRequired"));
      } else if (status === 401 && message === "code_invalid") {
        setCode("");
        toast.error(t("auth.verify.wrongCode"));
      } else if (status === 401 && message === "code_expired") {
        toast.error(t("auth.verify.codeExpired"));
        // Re-send silently so the user can retry without leaving the flow.
        try {
          await sendCode({ email, name });
          setResendCooldown(RESEND_COOLDOWN_SEC);
        } catch {
          /* toast will fire below */
        }
        setCode("");
      } else if (status === 429) {
        toast.error(t("auth.verify.tooManyRequests"));
      } else if (status === 401 && message === "invalid_share_token") {
        toast.error(t("auth.error.invalidShareToken"));
      } else if (status === 401 && message === "email_taken") {
        // This email already has an account. Say so, and point at the
        // sign-in — otherwise the person is stuck on a form that cannot
        // succeed, with a raw error code as the only explanation.
        setStep("form");
        setCode("");
        setEmailTaken(true);
        toast.error(t("auth.error.emailTaken"));
      } else {
        toast.error(message);
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResend = async () => {
    if (resendCooldown > 0) return;
    setIsSubmitting(true);
    try {
      const dispatched = await sendCode({ email, name });
      if (dispatched && dispatched.email_sent === false) {
        toast.error(t("auth.error.emailDispatchFailed"));
        return;
      }
      setResendCooldown(RESEND_COOLDOWN_SEC);
      toast.success(t("auth.verify.resent"));
      setCode("");
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message = error instanceof Error ? error.message : "";
      if (classifyDispatchFailure(status, message) === "email_taken") {
        setStep("form");
        setCode("");
        setEmailTaken(true);
        toast.error(t("auth.error.emailTaken"));
      } else {
        toast.error(t("auth.verify.resendFailed"));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (step === "form") {
    return (
      <div
        className="p-6 space-y-6 animate-in fade-in duration-500"
        ref={stepRef}
      >
        <div className="text-center space-y-2">
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {t("auth.title.register")}
          </h1>
          <p className="text-sm text-muted-foreground max-w-sm mx-auto leading-relaxed">
            {t("auth.register.subtitle")}
          </p>
        </div>

        <form onSubmit={handleStep1} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">{t("auth.field.fullName")} *</Label>
            <Input
              id="name"
              type="text"
              placeholder={t("auth.placeholder.fullName")}
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={isSubmitting}
              required
              className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
              data-testid="register-name"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="email">{t("auth.field.email")} *</Label>
            <Input
              id="email"
              type="email"
              placeholder={t("auth.placeholder.email")}
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (emailTaken) setEmailTaken(false);
              }}
              disabled={isSubmitting}
              required
              className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
              data-testid="register-email"
            />
            {emailTaken ? (
              <p
                className="text-xs text-destructive"
                role="alert"
                data-testid="register-email-taken"
              >
                {t("auth.error.emailTaken")}{" "}
                <Link
                  href={`/login?next=${encodeURIComponent(
                    `/register${window.location.search}`,
                  )}`}
                  className="underline underline-offset-2"
                  data-testid="register-email-taken-login"
                >
                  {t("auth.error.signInInstead")}
                </Link>
              </p>
            ) : null}
          </div>

          {hasShareContext ? (
            <div className="space-y-2">
              <Label htmlFor="phone">
                {t("auth.field.phoneNumber")}
                {claimPhone ? " *" : ""}
              </Label>
              <Input
                id="phone"
                type="tel"
                inputMode="tel"
                placeholder={t("auth.placeholder.phone")}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                disabled={isSubmitting}
                required={!!claimPhone}
                className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
                data-testid="register-phone"
                aria-describedby="register-phone-help"
              />
              <p
                id="register-phone-help"
                className="text-xs text-muted-foreground"
              >
                {claimPhone
                  ? t("auth.register.phonePrefilled")
                  : t("auth.register.phoneHelp")}
              </p>
            </div>
          ) : null}

          <div className="space-y-2">
            <Label htmlFor="password">{t("auth.field.password")} *</Label>
            <Input
              id="password"
              type="password"
              placeholder={t("auth.placeholder.password")}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={isSubmitting}
              required
              minLength={6}
              className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
              data-testid="register-password"
            />
            <p className="text-xs text-muted-foreground">
              {t("auth.validation.passwordMin")}
            </p>
          </div>

          <div className="space-y-2">
            <Label htmlFor="confirmPassword">
              {t("auth.field.confirmPassword")} *
            </Label>
            <Input
              id="confirmPassword"
              type="password"
              placeholder={t("auth.placeholder.confirmPassword")}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              disabled={isSubmitting}
              required
              minLength={6}
              className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
              data-testid="register-confirm-password"
              aria-invalid={
                confirmPassword.length > 0 && confirmPassword !== password
              }
            />
            {confirmPassword.length > 0 && confirmPassword !== password ? (
              <p
                className="text-xs text-destructive"
                data-testid="register-confirm-password-error"
              >
                {t("auth.validation.passwordsMustMatch")}
              </p>
            ) : null}
          </div>

          {showPin ? (
            <div className="space-y-2">
              <Label htmlFor="pin">{t("auth.field.pin")}</Label>
              <Input
                id="pin"
                type="password"
                inputMode="numeric"
                pattern="[0-9]*"
                maxLength={6}
                value={pin}
                onChange={(e) => {
                  const value = e.target.value.replace(/\D/g, "").slice(0, 6);
                  setPin(value);
                }}
                disabled={isSubmitting}
                placeholder={t("auth.placeholder.pin")}
                className="h-11 bg-muted/40 border-transparent focus:bg-background transition-colors"
                data-testid="register-pin"
              />
            </div>
          ) : null}

          <Button
            type="submit"
            className="w-full h-11 font-bold shadow-lg shadow-primary/10 hover:shadow-primary/20 transition-shadow"
            disabled={isSubmitting}
            data-testid="register-submit"
          >
            {isSubmitting
              ? t("auth.action.registering")
              : t("auth.action.register")}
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
                  pin: pin || undefined,
                }
              : undefined
          }
        />

        <div className="text-center text-sm">
          <span className="text-muted-foreground">
            {t("auth.link.haveAccount")}{" "}
          </span>
          <Link
            href="/login"
            className="text-primary hover:underline font-medium"
          >
            {t("auth.link.login")}
          </Link>
        </div>
      </div>
    );
  }

  // step === "code"
  return (
    <div
      className="p-6 space-y-6 animate-in fade-in duration-500"
      ref={stepRef}
    >
      <div className="text-center space-y-2">
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          {t("auth.verify.title")}
        </h1>
        <p className="text-sm text-muted-foreground max-w-sm mx-auto leading-relaxed">
          {t("auth.verify.subtitle", { email })}
        </p>
      </div>

      <div className="my-6">
        <OtpInput
          ariaLabel={t("auth.verify.title")}
          length={CODE_LENGTH}
          value={code}
          onChange={setCode}
          onComplete={handleVerify}
          disabled={isSubmitting}
          data-testid="register-otp"
        />
      </div>

      <Button
        type="button"
        className="w-full h-11 font-bold shadow-lg shadow-primary/10 hover:shadow-primary/20 transition-shadow"
        disabled={isSubmitting}
        onClick={handleVerify}
        data-testid="register-verify-submit"
      >
        {t("auth.verify.submit")}
      </Button>

      <div className="mt-4 text-center text-sm">
        {resendCooldown > 0 ? (
          <span className="text-muted-foreground">
            {t("auth.verify.resendIn", { seconds: resendCooldown })}
          </span>
        ) : (
          <button
            type="button"
            onClick={handleResend}
            disabled={isSubmitting}
            className="text-primary hover:underline font-medium"
            data-testid="register-resend"
          >
            {t("auth.verify.resend")}
          </button>
        )}
      </div>

      <div className="mt-6 text-center text-sm">
        <button
          type="button"
          onClick={() => {
            setStep("form");
            setCode("");
          }}
          disabled={isSubmitting}
          className="text-muted-foreground hover:underline"
          data-testid="register-edit-email"
        >
          {t("auth.verify.editEmail")}
        </button>
      </div>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col items-center justify-center min-h-screen bg-background">
          <div className="h-8 w-8 rounded-full border-2 border-primary/20 border-t-primary animate-spin" />
        </div>
      }
    >
      <RegisterPageInner />
    </Suspense>
  );
}
