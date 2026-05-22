"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { tenantApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import gsap from "gsap";

export default function JoinPage() {
  const router = useRouter();
  const { t } = useLocale();
  const [inviteCode, setInviteCode] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const cardRef = useRef<HTMLDivElement>(null);
  const titleRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

    tl.from(cardRef.current, {
      opacity: 0,
      y: 30,
      duration: 0.6,
    })
      .from(
        titleRef.current,
        {
          opacity: 0,
          y: 20,
          duration: 0.5,
        },
        "-=0.3",
      )
      .from(
        formRef.current,
        {
          opacity: 0,
          y: 20,
          duration: 0.5,
        },
        "-=0.3",
      );
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!inviteCode.trim()) {
      toast.error(t("home.enterInviteCode"));
      return;
    }

    try {
      setIsLoading(true);
      const tenant = await tenantApi.join({ invite_code: inviteCode.trim() });
      toast.success(t("home.toast.groupJoined"));
      window.location.href = `/t/${tenant.id}`;
    } catch (error) {
      console.error("Failed to join group:", error);
      toast.error(t("home.toast.invalidInviteCode"));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4 bg-muted/30">
      <div ref={cardRef} className="w-full max-w-md">
        <Card>
          <CardHeader className="space-y-1">
            <div ref={titleRef}>
              <CardTitle className="text-2xl font-bold text-center">
                {t("home.joinGroup")}
              </CardTitle>
            </div>
            <CardDescription className="text-center">
              {t("home.joinDesc")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form ref={formRef} onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <label htmlFor="inviteCode" className="text-sm font-medium">
                  {t("home.inviteCodeLabel")}
                </label>
                <Input
                  id="inviteCode"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  placeholder={t("home.enterInviteCode")}
                  className="font-mono"
                  autoFocus
                />
                <p className="text-xs text-muted-foreground">
                  {t("home.inviteCodeHelp")}
                </p>
              </div>

              <Button type="submit" className="w-full" disabled={isLoading}>
                {isLoading ? t("home.joining") : t("home.joinGroup")}
              </Button>

              <div className="text-center">
                <Button
                  type="button"
                  variant="link"
                  className="text-sm"
                  onClick={() => (window.location.href = "/init")}
                >
                  {t("home.backToHome")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
