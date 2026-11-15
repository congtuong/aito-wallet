"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/components/cash-out/context/auth";
import { authApi, ApiError } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { toast } from "sonner";
import Link from "next/link";
import {
  clearPendingVerification,
  getPendingVerification,
  type PendingVerification,
} from "@/lib/context/storage";

const CODE_LENGTH = 6;
const RESEND_COOLDOWN_SEC = 60;

/**
 * Standalone verify-email page. It lives outside the `(app)` shell because
 * one of its two visitors is not signed in yet.
 *
 * - **Signed in** (the banner, or after a 403 on a write mutation): the
 *   email comes from `useAuth` and the backend keeps the password that was
 *   set at registration (`password: ""` means "don't overwrite").
 * - **Signed out** (login refused with `403 email_not_verified`): the
 *   email arrives in `?email=…` and the password travels in session
 *   storage, because claiming the code is what writes the real hash.
 */
export default function VerifyEmailPage() {
  return (
    <Suspense fallback={null}>
      <VerifyEmailInner />
    </Suspense>
  );
}

function VerifyEmailInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const emailParam = searchParams.get("email");
  const {
    user,
    isLoading,
    sendCode,
    verifyCode: verifyCodeFromAuth,
  } = useAuth();
  const { t } = useLocale();

  const [code, setCode] = useState("");
  // A logged-out visitor arrives from the login screen with `?email=…`
  // and the password they just typed in session storage; claiming the
  // code writes the real hash, so it must travel with them.
  const [pending, setPending] = useState<PendingVerification | null>(null);
  const [pendingLoaded, setPendingLoaded] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const inputsRef = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(id);
  }, [cooldown]);

  useEffect(() => {
    setPending(getPendingVerification(emailParam));
    setPendingLoaded(true);
  }, [emailParam]);

  const email = user?.email ?? pending?.email ?? null;

  useEffect(() => {
    if (isLoading || !pendingLoaded) return;
    if (!email) {
      // No session and no handoff: there is nothing to verify here.
      router.push("/login");
      return;
    }
    if (user?.email_verified) {
      router.push("/t/new");
    }
  }, [isLoading, pendingLoaded, user, email, router]);

  // Auto-submit when the code is fully entered.
  useEffect(() => {
    if (code.length !== CODE_LENGTH || isSubmitting) return;
    void handleVerify();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code]);

  if (isLoading || !pendingLoaded || !email) return null;

  const handleVerify = async () => {
    setIsSubmitting(true);
    try {
      // Route through the AuthProvider's verifyCode so handleAuth
      // updates `user` (the banner reads `user.email_verified`).
      // Calling authApi.verifyCode directly would leave the context
      // stale and the banner would stick around.
      await verifyCodeFromAuth({
        email,
        code,
        // A pending registration has no password yet, so the handoff
        // carries the one typed at login. An already-signed-in user
        // sends "" and the backend keeps their existing hash.
        password: pending?.password ?? "",
        confirm_password: pending?.password ?? "",
        name: user?.name ?? "",
      });
      clearPendingVerification();
      toast.success(t("auth.success.emailVerified"));
      router.push("/t/new");
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message = error instanceof Error ? error.message : "";
      if (status === 401 && message === "code_invalid") {
        setCode("");
        inputsRef.current[0]?.focus();
        toast.error(t("auth.verify.wrongCode"));
      } else if (status === 401 && message === "code_expired") {
        toast.error(t("auth.verify.codeExpired"));
        await triggerResend();
        setCode("");
        inputsRef.current[0]?.focus();
      } else if (status === 401 && message === "email_taken") {
        // Already verified — the banner should have cleared, but if
        // the user landed here out-of-band, bounce them home and let
        // the AuthProvider re-fetch to flip email_verified=true.
        toast.success(t("auth.success.emailVerified"));
        router.push("/t/new");
      } else if (status === 429) {
        toast.error(t("auth.verify.tooManyRequests"));
      } else {
        toast.error(t("auth.verify.wrongCode"));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const triggerResend = async () => {
    if (!email) return;
    try {
      // A signed-in user has the name the backend rotates; a visitor from
      // the login screen uses the resend bucket (the row already holds a
      // code, so no password or name is needed).
      const dispatched = user
        ? await sendCode({ email, name: user.name })
        : await authApi.resendCode({ email });
      if (dispatched && dispatched.email_sent === false) {
        toast.error(t("auth.error.emailDispatchFailed"));
        return;
      }
      setCooldown(RESEND_COOLDOWN_SEC);
      toast.success(t("auth.verify.resent"));
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message = error instanceof Error ? error.message : "";
      if (status === 409 && message === "email_taken") {
        // The address is verified already: this screen has nothing left to do.
        toast.success(t("auth.success.emailVerified"));
        router.push("/t/new");
        return;
      }
      toast.error(
        status === 503 || message === "email_dispatch_failed"
          ? t("auth.error.emailDispatchFailed")
          : t("auth.verify.resendFailed"),
      );
    }
  };

  const handleBoxChange = (idx: number, raw: string) => {
    const digit = raw.replace(/\D/g, "").slice(-1);
    const next = code.padEnd(CODE_LENGTH, "").split("");
    next[idx] = digit;
    let joined = next.join("").replace(/ /g, "");
    if (joined.length > CODE_LENGTH) joined = joined.slice(0, CODE_LENGTH);
    setCode(joined);
    if (digit && idx < CODE_LENGTH - 1) {
      inputsRef.current[idx + 1]?.focus();
    }
  };

  const handleKey = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !code[idx] && idx > 0) {
      inputsRef.current[idx - 1]?.focus();
    }
  };

  return (
    <div className="max-w-md mx-auto p-6">
      <div className="mb-6 text-center">
        <h1 className="text-2xl font-bold">{t("auth.verify.title")}</h1>
        <p className="text-sm text-muted-foreground mt-1">
          {t("auth.verify.subtitle", { email })}
        </p>
      </div>

      <div
        className="flex justify-center gap-2 my-6"
        data-testid="verify-email-otp-row"
      >
        {Array.from({ length: CODE_LENGTH }).map((_, idx) => (
          <Input
            key={idx}
            ref={(el) => {
              inputsRef.current[idx] = el;
            }}
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={1}
            value={code[idx] ?? ""}
            disabled={isSubmitting}
            onChange={(e) => handleBoxChange(idx, e.target.value)}
            onKeyDown={(e) => handleKey(idx, e)}
            className="w-12 h-14 text-center text-2xl"
            aria-label={`digit-${idx + 1}`}
            data-testid={`verify-email-otp-${idx}`}
          />
        ))}
      </div>

      <Button
        type="button"
        className="w-full"
        disabled={isSubmitting}
        onClick={handleVerify}
        data-testid="verify-email-submit"
      >
        {t("auth.verify.submit")}
      </Button>

      <div className="mt-4 text-center text-sm">
        {cooldown > 0 ? (
          <span className="text-muted-foreground">
            {t("auth.verify.resendIn", { seconds: cooldown })}
          </span>
        ) : (
          <button
            type="button"
            onClick={triggerResend}
            disabled={isSubmitting}
            className="text-primary hover:underline font-medium"
            data-testid="verify-email-resend"
          >
            {t("auth.verify.resend")}
          </button>
        )}
      </div>

      <div className="mt-6 text-center text-sm">
        <Link
          href="/"
          className="text-muted-foreground hover:underline"
          data-testid="verify-email-skip"
        >
          {t("auth.verify.skipForNow")}
        </Link>
      </div>
    </div>
  );
}
