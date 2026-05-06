"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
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
  const { register } = useAuth();
  const { t } = useLocale();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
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

    setIsLoading(true);
    try {
      await register(email, password, name, phone || undefined);
      toast.success(t("auth.success.register"));
      router.refresh();

      try {
        const tenants = await tenantApi.list();
        if (tenants.length > 0) {
          router.push(`/t/${tenants[0].id}`);
        } else {
          router.push("/");
        }
      } catch (e) {
        console.error("Failed to fetch tenants after register", e);
        router.push("/");
      }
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
