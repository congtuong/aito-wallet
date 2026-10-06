"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useLocale } from "@/lib/locale-context";
import { toast } from "sonner";

/**
 * Register page — accepts two flows:
 *  1. Direct signup: no query params → `/t/new` after success.
 *  2. Share-link flow: `?share_token=…&tenant_id=…` → atomic register+join
 *     server-side, then push to `/t/<id>/telegram-link`. If the tenant
 *     has an invite PIN, the backend returns 400 `pin_required` and we
 *     reveal the PIN field on the form so they can finish without leaving
 *     the page. Brand panel stays on the share landing; this page is
 *     deliberately generic.
 */
function RegisterPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { register } = useAuth();
  const { t } = useLocale();

  const shareToken = searchParams.get("share_token");
  const tenantId = searchParams.get("tenant_id");

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pin, setPin] = useState("");
  const [showPin, setShowPin] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!name || !email || !password) {
      toast.error(t("auth.validation.requiredFields"));
      return;
    }

    if (password.length < 6) {
      toast.error(t("auth.validation.passwordMin"));
      return;
    }

    if (showPin && pin && pin.length !== 6) {
      toast.error(t("auth.error.pinRequired"));
      return;
    }

    setIsLoading(true);
    try {
      const response = await register(email, password, name, undefined, {
        share_token: shareToken ?? undefined,
        tenant_id: tenantId ?? undefined,
        pin: pin || undefined,
      });
      toast.success(t("auth.success.register"));
      router.refresh();

      // Atomic register+join succeeded → land on the telegram-link
      // nudge so the new member can connect Telegram before the
      // dashboard. Without share context (direct signup) → /t/new.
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
        // Reveal the PIN field on this same page; do not navigate so
        // the user keeps their half-filled form.
        setShowPin(true);
        toast.info(t("auth.error.pinRequired"));
      } else if (status === 401) {
        toast.error(t("auth.error.invalidShareToken"));
      } else {
        toast.error(message);
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="p-6">
      <div className="mb-6 text-center">
        <h1 className="text-2xl font-bold">{t("auth.title.register")}</h1>
        <p className="text-sm text-muted-foreground mt-1">
          {t("auth.register.subtitle")}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="name">{t("auth.field.fullName")} *</Label>
          <Input
            id="name"
            type="text"
            placeholder={t("auth.placeholder.fullName")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={isLoading}
            required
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
            onChange={(e) => setEmail(e.target.value)}
            disabled={isLoading}
            required
            data-testid="register-email"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="password">{t("auth.field.password")} *</Label>
          <Input
            id="password"
            type="password"
            placeholder={t("auth.placeholder.password")}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            disabled={isLoading}
            required
            minLength={6}
            data-testid="register-password"
          />
          <p className="text-xs text-muted-foreground">
            {t("auth.validation.passwordMin")}
          </p>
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
              disabled={isLoading}
              placeholder={t("auth.placeholder.pin")}
              data-testid="register-pin"
            />
          </div>
        ) : null}

        <Button
          type="submit"
          className="w-full"
          disabled={isLoading}
          data-testid="register-submit"
        >
          {isLoading ? t("auth.action.registering") : t("auth.action.register")}
        </Button>
      </form>

      <div className="mt-6 text-center text-sm">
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
