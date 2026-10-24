"use client";

import { useState, useEffect, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { useLocale } from "@/components/members/context/locale-context";
import { toast } from "sonner";
import { AlertCircle, CheckCircle2, ArrowLeft } from "lucide-react";

function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token");
  const { t } = useLocale();

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);

  useEffect(() => {
    if (!token) {
      toast.error(t("auth.error.loginFailed"));
    }
  }, [token, t]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!token) {
      toast.error(t("auth.error.loginFailed"));
      return;
    }

    if (!password || !confirmPassword) {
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

    setIsLoading(true);
    try {
      await authApi.resetPassword({
        token,
        new_password: password,
      });
      setIsSubmitted(true);
      toast.success(t("auth.success.passwordReset"));
    } catch (error) {
      const message =
        error instanceof Error ? error.message : t("auth.error.loginFailed");
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  };

  if (!token) {
    return (
      <div className="p-8 text-center space-y-6 animate-in fade-in duration-500">
        <div className="mx-auto w-16 h-16 bg-destructive/10 text-destructive rounded-full flex items-center justify-center">
          <AlertCircle className="w-10 h-10" />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {t("auth.error.invalidResetToken")}
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed max-w-sm mx-auto">
            {t("auth.error.invalidResetTokenBody")}
          </p>
        </div>
        <div className="pt-4 border-t border-primary/5">
          <Link
            href="/forgot-password"
            className="inline-flex items-center gap-2 text-sm text-primary hover:underline font-medium"
          >
            <ArrowLeft className="w-4 h-4" />
            {t("auth.title.forgotPassword")}
          </Link>
        </div>
      </div>
    );
  }

  if (isSubmitted) {
    return (
      <div className="p-8 text-center space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
        <div className="mx-auto w-16 h-16 bg-primary/10 text-primary rounded-full flex items-center justify-center">
          <CheckCircle2 className="w-10 h-10" />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {t("auth.title.resetPassword")}
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed max-w-sm mx-auto">
            {t("auth.success.passwordReset")}
          </p>
        </div>
        <div className="pt-4 border-t border-primary/5">
          <Link
            href="/login"
            className="inline-flex items-center gap-2 text-sm text-primary hover:underline font-medium"
          >
            <ArrowLeft className="w-4 h-4" />
            {t("auth.link.login")}
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 animate-in fade-in duration-500">
      <div className="text-center space-y-2">
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          {t("auth.title.resetPassword")}
        </h1>
        <p className="text-sm text-muted-foreground max-w-sm mx-auto leading-relaxed">
          {t("auth.resetPassword.subtitle")}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="password">{t("auth.field.newPassword")}</Label>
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

        <div className="space-y-2">
          <Label htmlFor="confirm-password">
            {t("auth.field.confirmNewPassword")}
          </Label>
          <Input
            id="confirm-password"
            type="password"
            placeholder={t("auth.placeholder.password")}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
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
          {isLoading
            ? t("auth.action.sending")
            : t("auth.action.resetPassword")}
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  const { t } = useLocale();

  return (
    <Suspense
      fallback={
        <div className="p-8 text-center flex flex-col items-center justify-center space-y-4">
          <div className="h-8 w-8 animate-spin border-4 border-primary border-t-transparent rounded-full" />
          <p className="text-muted-foreground text-sm">{t("common.loading")}</p>
        </div>
      }
    >
      <ResetPasswordForm />
    </Suspense>
  );
}
