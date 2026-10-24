"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/cash-out/context/auth";
import { authApi, ApiError } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { toast } from "sonner";
import Link from "next/link";

const CODE_LENGTH = 6;
const RESEND_COOLDOWN_SEC = 60;

/**
 * Standalone verify-email page. Reached from the banner (or after a 403
 * on a write mutation). The user is already logged in; we just verify the
 * code and bounce them back to where they were going.
 *
 * The user's email is implicit (read from `useAuth`); the page itself
 * doesn't collect the password — that was set during register.
 */
export default function VerifyEmailPage() {
  const router = useRouter();
  const {
    user,
    isLoading,
    sendCode,
    verifyCode: verifyCodeFromAuth,
  } = useAuth();
  const { t } = useLocale();

  const [code, setCode] = useState("");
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
    if (isLoading) return;
    if (!user) {
      router.push("/login");
      return;
    }
    if (user.email_verified) {
      router.push("/");
    }
  }, [isLoading, user, router]);

  // Auto-submit when the code is fully entered.
  useEffect(() => {
    if (code.length !== CODE_LENGTH || isSubmitting) return;
    void handleVerify();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code]);

  if (isLoading || !user) return null;

  const handleVerify = async () => {
    setIsSubmitting(true);
    try {
      // Route through the AuthProvider's verifyCode so handleAuth
      // updates `user` (the banner reads `user.email_verified`).
      // Calling authApi.verifyCode directly would leave the context
      // stale and the banner would stick around.
      await verifyCodeFromAuth({
        email: user.email,
        code,
        // Password/name are server-side from the in-flight send-code
        // row; we only need code + email here. The backend treats
        // empty password as "don't overwrite the existing hash", and
        // the match-check is a no-op when both fields are empty.
        password: "",
        confirm_password: "",
        name: user.name,
      });
      toast.success(t("auth.success.emailVerified"));
      router.push("/");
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
        router.push("/");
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
    try {
      await sendCode({ email: user.email, name: user.name });
      setCooldown(RESEND_COOLDOWN_SEC);
      toast.success(t("auth.verify.resent"));
    } catch {
      toast.error(t("auth.verify.resendFailed"));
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
          {t("auth.verify.subtitle", { email: user.email })}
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
