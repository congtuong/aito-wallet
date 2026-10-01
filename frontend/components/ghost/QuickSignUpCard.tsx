"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { useLocale } from "@/lib/locale-context";
import { toast } from "sonner";
import gsap from "gsap";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { UserPlus, Sparkles } from "lucide-react";
import { useGsapContext } from "@/lib/motion/gsap-context";

interface QuickSignUpCardProps {
  memberName: string;
  memberPhone?: string | null;
  memberUserId?: string | null;
  tenantId: string;
}

export default function QuickSignUpCard({
  memberName,
  memberPhone,
  memberUserId,
  tenantId,
}: QuickSignUpCardProps) {
  const { register } = useAuth();
  const { t } = useLocale();
  const router = useRouter();

  const [isExpanded, setIsExpanded] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [name, setName] = useState(memberName);
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState(memberPhone ?? "");
  const [password, setPassword] = useState("");

  const cardRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setName(memberName);
    setPhone(memberPhone ?? "");
  }, [memberName, memberPhone]);

  // GSAP mount fade — wrapped in useGsapContext so cleanup runs on unmount
  // (the previous useEffect+gsap.fromTo leaked tweens across remounts).
  useGsapContext((ctx) => {
    if (!cardRef.current) return;
    ctx.add(() => {
      gsap.fromTo(
        cardRef.current,
        { opacity: 0, y: 15 },
        { opacity: 1, y: 0, duration: 0.5, ease: "expo.out" },
      );
    });
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!name || !email || !password) {
      toast.error(t("ghost.signup.validation.required"));
      return;
    }
    if (password.length < 6) {
      toast.error(t("ghost.signup.validation.passwordMin"));
      return;
    }

    setIsLoading(true);
    try {
      await register(email, password, name, phone || undefined);
      toast.success(t("ghost.signup.success"));
      router.push(`/t/${tenantId}`);
    } catch (err: unknown) {
      const message =
        err instanceof Error
          ? err.message
          : t("ghost.signup.error.failed");
      toast.error(message);
    } finally {
      setIsLoading(false);
    }
  }, [name, email, password, phone, register, t, router, tenantId]);

  if (memberUserId) {
    return null;
  }

  return (
    <div ref={cardRef}>
      <Card className="border-primary/10 shadow-lg shadow-primary/[0.02] bg-card rounded-[2.5rem] overflow-hidden">
        <CardContent className="p-6 md:p-8">
          {!isExpanded ? (
            <button
              onClick={() => setIsExpanded(true)}
              className="w-full flex items-center gap-4 group text-left"
            >
              <div className="h-14 w-14 rounded-2xl bg-primary/5 border border-primary/10 flex items-center justify-center shrink-0 group-hover:bg-primary/10 transition-colors">
                <UserPlus className="h-6 w-6" />
              </div>
              <div className="min-w-0">
                <p className="font-heading font-bold text-lg group-hover:text-primary transition-colors">
                  {t("ghost.signup.cta")}
                </p>
                <p className="text-sm text-muted-foreground font-medium">
                  {t("ghost.signup.ctaDescription")}
                </p>
              </div>
              <Sparkles className="h-5 w-5 text-emerald-500 shrink-0 ml-auto" />
            </button>
          ) : (
            <div className="space-y-6">
              <div>
                <h3 className="font-heading font-bold text-xl">
                  {t("ghost.signup.title")}
                </h3>
                <p className="text-sm text-muted-foreground mt-1">
                  {t("ghost.signup.subtitle")}
                </p>
              </div>

              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="signup-name">{t("ghost.signup.name")}</Label>
                  <Input
                    id="signup-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    disabled={isLoading}
                    className="rounded-xl h-11"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="signup-email">
                    {t("ghost.signup.email")}
                  </Label>
                  <Input
                    id="signup-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    disabled={isLoading}
                    placeholder="you@example.com"
                    className="rounded-xl h-11"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="signup-phone">
                    {t("ghost.signup.phone")}
                  </Label>
                  <Input
                    id="signup-phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    disabled={isLoading}
                    placeholder="0912345678"
                    className="rounded-xl h-11"
                  />
                  <p className="text-xs text-accent font-medium">
                    {t("ghost.signup.phoneHint")}
                  </p>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="signup-password">
                    {t("ghost.signup.password")}
                  </Label>
                  <Input
                    id="signup-password"
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    disabled={isLoading}
                    className="rounded-xl h-11"
                  />
                  <p className="text-xs text-muted-foreground">
                    {t("ghost.signup.passwordHint")}
                  </p>
                </div>
              </div>

              <div className="flex gap-3">
                <Button
                  variant="outline"
                  className="h-12 rounded-xl flex-1 font-bold border-primary/10"
                  onClick={() => setIsExpanded(false)}
                  disabled={isLoading}
                >
                  {t("ghost.signup.cancel")}
                </Button>
                <Button
                  className="h-12 rounded-xl flex-1 font-bold bg-primary text-primary-foreground hover:scale-[1.02] active:scale-[0.98] transition-all shadow-xl shadow-primary/20"
                  onClick={handleSubmit}
                  disabled={isLoading}
                >
                  {isLoading
                    ? t("ghost.signup.submitting")
                    : t("ghost.signup.submit")}
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
