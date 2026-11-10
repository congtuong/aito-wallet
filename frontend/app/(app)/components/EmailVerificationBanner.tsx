"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/components/cash-out/context/auth";
import { authApi, ApiError } from "@/lib/api";
import { useRouter } from "next/navigation";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
import { toast } from "sonner";
import { Mail } from "lucide-react";

const RESEND_COOLDOWN_SEC = 60;

/**
 * Banner mounted on the authenticated app shell when the current user has
 * an unverified email. Stays visible until verification completes. The
 * resend button hits the existing `/api/auth/register/resend-code` route,
 * which is rate-limited per-email server-side.
 */
export function EmailVerificationBanner() {
  const { user, isLoading } = useAuth();
  const { t } = useLocale();
  const router = useRouter();
  const [cooldown, setCooldown] = useState(0);
  const [isResending, setIsResending] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(id);
  }, [cooldown]);

  if (isLoading) return null;
  if (!user) return null;
  if (user.email_verified) return null;

  const handleResend = async () => {
    if (cooldown > 0 || isResending) return;
    setIsResending(true);
    try {
      const dispatched = await authApi.resendCode({ email: user.email });
      if (dispatched && dispatched.email_sent === false) {
        toast.error(t("auth.error.emailDispatchFailed"));
        return;
      }
      toast.success(t("auth.verify.resent"));
      setCooldown(RESEND_COOLDOWN_SEC);
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      const message = error instanceof Error ? error.message : "";
      if (status === 409 && message === "email_taken") {
        toast.success(t("auth.success.emailVerified"));
        router.refresh();
        return;
      }
      toast.error(
        status === 503 || message === "email_dispatch_failed"
          ? t("auth.error.emailDispatchFailed")
          : status === 429
            ? t("auth.verify.tooManyRequests")
            : t("auth.verify.resendFailed"),
      );
    } finally {
      setIsResending(false);
    }
  };

  return (
    <div
      className="w-full bg-signal-warning-muted border-b border-signal-warning/20 px-4 py-3 flex items-center gap-3"
      role="alert"
      data-testid="email-verification-banner"
    >
      <Mail className="h-5 w-5 text-signal-warning shrink-0" />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-foreground">
          {t("auth.banner.title")}
        </p>
        <p className="text-xs text-muted-foreground truncate">
          {t("auth.banner.body")}
        </p>
      </div>
      {cooldown > 0 ? (
        <span className="text-xs text-muted-foreground whitespace-nowrap">
          {t("auth.verify.resendIn", { seconds: cooldown })}
        </span>
      ) : (
        <Button
          variant="outline"
          size="sm"
          onClick={handleResend}
          disabled={isResending}
          data-testid="banner-resend"
          className="border-signal-warning/30 bg-card text-foreground hover:bg-signal-warning-muted"
        >
          {t("auth.banner.resend")}
        </Button>
      )}
      <Link
        href="/verify-email"
        className="text-sm font-medium text-foreground hover:underline whitespace-nowrap"
        data-testid="banner-verify-now"
      >
        {t("auth.banner.verifyNow")}
      </Link>
    </div>
  );
}
