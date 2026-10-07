"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ContinueWithGoogleButton } from "@/components/auth/ContinueWithGoogleButton";
import { useLocale } from "@/lib/locale-context";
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
  const { login } = useAuth();
  const { t } = useLocale();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);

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
      // unauthenticated user tried to open an (app) page. Fall back to "/"
      // for the normal login flow. Only allow same-origin paths so an
      // attacker can't open-redirect via the query string.
      const next = searchParams.get("next");
      const safeNext =
        next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
      router.refresh();
      router.push(safeNext);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : t("auth.error.loginFailed");
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="p-6">
      <div className="mb-6 text-center">
        <h1 className="text-2xl font-bold">{t("auth.title.login")}</h1>
        <p className="text-sm text-muted-foreground mt-1">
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
          />
        </div>

        <Button type="submit" className="w-full" disabled={isLoading}>
          {isLoading ? t("auth.action.loggingIn") : t("auth.action.login")}
        </Button>
      </form>

      <div className="my-4 flex items-center gap-3 text-xs uppercase text-muted-foreground">
        <span className="h-px flex-1 bg-border" />
        <span>or</span>
        <span className="h-px flex-1 bg-border" />
      </div>

      <ContinueWithGoogleButton />

      <div className="mt-6 text-center text-sm">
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
