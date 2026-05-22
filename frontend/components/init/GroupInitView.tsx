"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { Trophy, Users, ArrowRight, Loader2, Plus, LogIn } from "lucide-react";
import { toast } from "sonner";
import { tenantApi } from "@/lib/api";
import { clearLastTenantId, getLastTenantId } from "@/lib/storage";
import type { TenantResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";

export function GroupInitView() {
  const router = useRouter();
  const { user } = useAuth();
  const { t } = useLocale();
  const [tenants, setTenants] = useState<TenantResponse[]>([]);
  const [isLoadingTenants, setIsLoadingTenants] = useState(true);
  const [newTenantName, setNewTenantName] = useState("");
  const [groupPin, setGroupPin] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  const heroRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let isMounted = true;

    tenantApi
      .list()
      .then((items) => {
        if (!isMounted) return;
        setTenants(items);

        const lastTenantId = getLastTenantId();
        if (lastTenantId && items.some((tenant) => tenant.id === lastTenantId)) {
          router.push(`/t/${lastTenantId}/dashboard`);
          return;
        }

        if (lastTenantId && !items.some((tenant) => tenant.id === lastTenantId)) {
          clearLastTenantId();
        }
      })
      .catch(() => {
        if (!isMounted) return;
        toast.error(t("home.toast.createFailed"));
      })
      .finally(() => {
        if (!isMounted) return;
        setIsLoadingTenants(false);
      });

    return () => {
      isMounted = false;
    };
  }, [router, t]);

  useEffect(() => {
    if (!heroRef.current || isLoadingTenants) return;

    gsap.set(
      [
        heroRef.current,
        ...(cardsRef.current?.children ? Array.from(cardsRef.current.children) : []),
      ],
      {
        opacity: 0,
        y: 20,
      },
    );

    const timeline = gsap.timeline();

    timeline.to(heroRef.current, {
      opacity: 1,
      y: 0,
      duration: 0.5,
      ease: "power2.out",
    });

    const targets = cardsRef.current?.children
      ? Array.from(cardsRef.current.children)
      : [];

    if (targets.length > 0) {
      timeline.to(
        targets,
        {
          opacity: 1,
          y: 0,
          stagger: 0.1,
          duration: 0.4,
          ease: "power2.out",
        },
        "-=0.3",
      );
    }
  }, [isLoadingTenants]);

  async function handleCreateTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!newTenantName.trim()) return;
    if (groupPin.length > 0 && groupPin.length !== 4) {
      toast.error(t("home.pinHelp") || "PIN must be exactly 4 digits");
      return;
    }

    try {
      setIsCreating(true);
      const tenant = await tenantApi.create({
        name: newTenantName.trim(),
        pin: groupPin.trim() || undefined,
      });
      toast.success(t("home.toast.groupCreated"));
      window.location.href = `/t/${tenant.id}`;
    } catch {
      toast.error(t("home.toast.createFailed"));
    } finally {
      setIsCreating(false);
    }
  }

  if (isLoadingTenants) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div ref={heroRef} className="mb-8">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Trophy className="h-8 w-8 text-primary" />
            <div>
              <h1 className="text-3xl font-bold tracking-tight">{t("home.title")}</h1>
              <p className="text-muted-foreground">
                {t("home.hello", { name: user?.name ?? "" })}
              </p>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={() => router.push("/")}>
            {t("home.backToLanding")}
          </Button>
        </div>
      </div>

      <div ref={cardsRef} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plus className="h-5 w-5" /> {t("home.createNewGroup")}
            </CardTitle>
            <CardDescription>{t("home.createDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateTenant} className="space-y-4">
              <div className="space-y-2">
                <label htmlFor="groupName" className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                  {t("settings.group.name") || "Group Name"}
                </label>
                <Input
                  id="groupName"
                  placeholder={t("home.groupNamePlaceholder")}
                  value={newTenantName}
                  onChange={(e) => setNewTenantName(e.target.value)}
                  disabled={isCreating}
                  className="h-11"
                  required
                />
              </div>

              <div className="space-y-2">
                <label htmlFor="groupPin" className="text-sm font-semibold uppercase tracking-wider text-muted-foreground flex items-center justify-between">
                  <span>{t("home.pinLabel")} ({t("settings.pin.placeholder") ? "Optional" : "Tùy chọn"})</span>
                  {groupPin.length > 0 && (
                    <span className="text-xs text-muted-foreground font-mono">
                      {groupPin.length}/4
                    </span>
                  )}
                </label>
                <Input
                  id="groupPin"
                  type="password"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  maxLength={4}
                  placeholder={t("home.pinPlaceholder") || "4-digit PIN (e.g. 1234)"}
                  value={groupPin}
                  onChange={(e) => {
                    const value = e.target.value.replace(/\D/g, "").slice(0, 4);
                    setGroupPin(value);
                  }}
                  disabled={isCreating}
                  className="font-mono text-center tracking-[0.5em] text-lg h-11 max-w-[200px]"
                />
                <p className="text-xs text-muted-foreground">
                  {t("settings.pin.desc") || "Add an extra layer of security by requiring a 4-digit PIN for new members joining the group."}
                </p>
              </div>

              <Button
                type="submit"
                className="w-full h-11 font-bold"
                disabled={isCreating || !newTenantName.trim() || (groupPin.length > 0 && groupPin.length !== 4)}
              >
                {isCreating ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {t("settings.common.saving") || "Creating..."}
                  </>
                ) : (
                  t("home.create")
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <LogIn className="h-5 w-5" /> {t("home.joinGroup")}
            </CardTitle>
            <CardDescription>{t("home.joinDesc")}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="outline" className="w-full" onClick={() => router.push("/join")}>
              {t("home.enterInviteCode")}
            </Button>
          </CardContent>
        </Card>

        {tenants.length > 0 && (
          <div>
            <h2 className="text-xl font-semibold mb-3 flex items-center gap-2">
              <Users className="h-5 w-5" /> {t("home.yourGroups")}
            </h2>
            <div className="grid gap-3">
              {tenants.map((tenant) => (
                <button
                  key={tenant.id}
                  type="button"
                  onClick={() => (window.location.href = `/t/${tenant.id}`)}
                  className="text-left"
                >
                  <Card className="hover:border-primary/50 transition-colors cursor-pointer">
                    <CardContent className="flex items-center justify-between py-4">
                      <div className="flex items-center gap-3">
                        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10">
                          <Trophy className="h-5 w-5 text-primary" />
                        </div>
                        <div>
                          <p className="font-medium">{tenant.name}</p>
                          <p className="text-sm text-muted-foreground">
                            {t("home.inviteCode", {
                              code: tenant.invite_code,
                            })}
                          </p>
                        </div>
                      </div>
                      <ArrowRight className="h-5 w-5 text-muted-foreground" />
                    </CardContent>
                  </Card>
                </button>
              ))}
            </div>
          </div>
        )}

        {tenants.length === 0 && (
          <div className="text-center py-8 text-muted-foreground">
            <p>{t("home.noGroups")}</p>
            <p className="text-sm mt-1">{t("home.noGroupsDesc")}</p>
          </div>
        )}
      </div>
    </div>
  );
}
