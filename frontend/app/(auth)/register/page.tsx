"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { tenantApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useLocale } from "@/lib/locale-context";
import { toast } from "sonner";

export default function RegisterPage() {
  const router = useRouter();
  const params = useSearchParams();
  const { register } = useAuth();
  const { t } = useLocale();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  // Pre-fill phone from ?phone= so the share-portal flow doesn't make the
  // user retype it.
  const [phone, setPhone] = useState(params.get("phone") ?? "");
  const [isLoading, setIsLoading] = useState(false);

  // Same-origin path only. Allows the post-register flow to continue into
  // the share-portal instead of dropping the user on /init. Rejects
  // absolute URLs and protocol-relative (`//x`).
  function safeReturnUrl(raw: string | null): string | null {
    if (!raw) return null;
    if (!raw.startsWith("/")) return null;
    if (raw.startsWith("//")) return null;
    if (/^\/t\/[^/]+\/share\//.test(raw)) return raw;
    return null;
  }

  // Auto-join the share-portal tenant when the user came in via a share
  // link.
  // Returns the destination path so the caller can push to it.
  // - join succeeds        → /t/<tid>/share/dashboard
  // - join needs PIN       → /t/<tid>/share/pin?share_token=…
  // - no share-portal ctx  → null (caller falls back to safeReturnUrl/init)
  async function tryAutoJoin(): Promise<string | null> {
    const tid = params.get("tid");
    const shareToken = params.get("t");
    const inviteCode = params.get("inviteCode");
    if (!tid || !shareToken) return null;
    try {
      const tenant = await tenantApi.join({
        invite_code: inviteCode ?? undefined,
        share_token: shareToken,
        tenant_id: tid,
      });
      void tenant;
      return `/t/${tid}/share/dashboard`;
    } catch (err: unknown) {
      const e = err as { status?: number; message?: string };
      // Backend returns 400 with "PIN is required" when the tenant has an
      // invite PIN set; share/pin collects it post-login.
      if (e.status === 400 && /PIN/i.test(e.message ?? "")) {
        const search = new URLSearchParams({ share_token: shareToken });
        if (inviteCode) search.set("code", inviteCode);
        return `/t/${tid}/share/pin?${search.toString()}`;
      }
      // Anything else: don't trap the user — fall through to safeReturnUrl.
      return null;
    }
  }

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

    setIsLoading(true);
    try {
      await register(email, password, name, phone || undefined);
      toast.success(t("auth.success.register"));
      router.refresh();

      // Try auto-join first (QR/portal flow with brand-new phone).
      // Falls back to honoring ?return=, then to /init.
      const autoJoinTarget = await tryAutoJoin();
      const target =
        autoJoinTarget ?? safeReturnUrl(params.get("return")) ?? "/init";
      router.push(target);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : t("auth.error.registerFailed");
      toast.error(message);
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
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="phone">{t("auth.field.phoneNumber")}</Label>
          <Input
            id="phone"
            type="tel"
            placeholder={t("auth.placeholder.phone")}
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            disabled={isLoading}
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
          />
          <p className="text-xs text-muted-foreground">
            {t("auth.validation.passwordMin")}
          </p>
        </div>

        <Button type="submit" className="w-full" disabled={isLoading}>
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
