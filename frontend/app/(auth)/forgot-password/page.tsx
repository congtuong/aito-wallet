"use client";

import { useState } from "react";
import Link from "next/link";
import { authApi } from "@/lib/api/auth";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { useLocale } from "@/components/members/context/locale-context";
import { toast } from "sonner";
import { AlertCircle, CheckCircle2, ArrowLeft } from "lucide-react";

export default function ForgotPasswordPage() {
  const { t } = useLocale();
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email) {
      toast.error(t("auth.validation.requiredFields"));
      return;
    }

    setIsLoading(true);
    try {
      await authApi.forgotPassword(email);
      setIsSubmitted(true);
      toast.success(t("auth.success.resetLinkSent"));
    } catch (error) {
      const message =
        error instanceof Error ? error.message : t("auth.error.loginFailed");
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  };

  if (isSubmitted) {
    return (
      <div className="p-8 text-center space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
        <div className="mx-auto w-16 h-16 bg-emerald-500/10 text-emerald-500 rounded-full flex items-center justify-center">
          <CheckCircle2 className="w-10 h-10" />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            {t("auth.title.forgotPassword")}
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed max-w-sm mx-auto">
            {t("auth.success.resetLinkSent")}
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
          {t("auth.title.forgotPassword")}
        </h1>
        <p className="text-sm text-muted-foreground max-w-sm mx-auto leading-relaxed">
          {t("auth.forgotPassword.subtitle")}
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
            className="h-11 bg-muted/40 border-transparent focus:bg-background transition-all"
          />
        </div>

        <Button
          type="submit"
          className="w-full h-11 font-bold shadow-lg shadow-primary/10 hover:shadow-primary/20 transition-all"
          disabled={isLoading}
        >
          {isLoading
            ? t("auth.action.sending")
            : t("auth.action.sendResetLink")}
        </Button>
      </form>

      <div className="text-center pt-2 border-t border-primary/5">
        <Link
          href="/login"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-primary hover:underline font-medium transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          {t("auth.link.login")}
        </Link>
      </div>
    </div>
  );
}
