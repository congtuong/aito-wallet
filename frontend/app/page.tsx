"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import gsap from "gsap";
import { useAuth } from "@/lib/auth";
import { tenantApi } from "@/lib/api";
import { getLastTenantId } from "@/lib/storage";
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
import { Trophy, Users, ArrowRight, Loader2, Plus, LogIn } from "lucide-react";
import { toast } from "sonner";
import { LandingView } from "@/components/landing/LandingView";
import { useLocale } from "@/lib/locale-context";

export default function HomePage() {
  const router = useRouter();
  const { user, isLoading: authLoading } = useAuth();
  const { t } = useLocale();
  const [mounted, setMounted] = useState(false);
  const [tenants, setTenants] = useState<TenantResponse[]>([]);
  const [isLoadingTenants, setIsLoadingTenants] = useState(true);
  const [newTenantName, setNewTenantName] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  const heroRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted || !user) {
      setIsLoadingTenants(false);
      return;
    }

    tenantApi
      .list()
      .then(setTenants)
      .catch(console.error)
      .finally(() => setIsLoadingTenants(false));
  }, [user, mounted]);

  // Auto-redirect to last active tenant if available
  useEffect(() => {
    if (!mounted || !user || isLoadingTenants || tenants.length === 0) return;

    const lastId = getLastTenantId();
    if (lastId && tenants.some((t) => t.id === lastId)) {
      router.push(`/t/${lastId}/dashboard`);
    }
  }, [user, isLoadingTenants, tenants, router, mounted]);

  useEffect(() => {
    if (!mounted || !heroRef.current) return;

    // Ensure initial state is ready for animation
    gsap.set(
      [
        heroRef.current,
        ...(cardsRef.current?.children
          ? Array.from(cardsRef.current.children)
          : []),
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
  }, [tenants, authLoading]);

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTenantName.trim()) return;

    setIsCreating(true);
    try {
      const tenant = await tenantApi.create({ name: newTenantName.trim() });
      toast.success(t("home.toast.groupCreated"));
      window.location.href = `/t/${tenant.id}`;
    } catch {
      toast.error(t("home.toast.createFailed"));
    } finally {
      setIsCreating(false);
    }
  };

  // Auth loading or not mounted
  if (!mounted || authLoading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Not logged in - show landing page
  if (!user) {
    return <LandingView />;
  }

  // Logged in - show tenant picker
  return (
    <div className="min-h-screen bg-background">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div ref={heroRef} className="mb-8">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Trophy className="h-8 w-8 text-primary" />
              <div>
                <h1 className="text-3xl font-bold tracking-tight">
                  {t("home.title")}
                </h1>
                <p className="text-muted-foreground">
                  {t("home.hello", { name: user.name })}
                </p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push("/profile")}
            >
              {t("common.profile")}
            </Button>
          </div>
        </div>

        {isLoadingTenants ? (
          <div className="flex justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div ref={cardsRef} className="space-y-6">
            {/* Create new tenant */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Plus className="h-5 w-5" /> {t("home.createNewGroup")}
                </CardTitle>
                <CardDescription>{t("home.createDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreateTenant} className="flex gap-3">
                  <div className="flex-1">
                    <Input
                      placeholder={t("home.groupNamePlaceholder")}
                      value={newTenantName}
                      onChange={(e) => setNewTenantName(e.target.value)}
                      disabled={isCreating}
                    />
                  </div>
                  <Button
                    type="submit"
                    disabled={isCreating || !newTenantName.trim()}
                  >
                    {isCreating ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      t("home.create")
                    )}
                  </Button>
                </form>
              </CardContent>
            </Card>

            {/* Join existing tenant */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <LogIn className="h-5 w-5" /> {t("home.joinGroup")}
                </CardTitle>
                <CardDescription>{t("home.joinDesc")}</CardDescription>
              </CardHeader>
              <CardContent>
                <div onClick={() => (window.location.href = "/join")}>
                  <Button variant="outline" className="w-full">
                    {t("home.enterInviteCode")}
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Existing tenants */}
            {tenants.length > 0 && (
              <div>
                <h2 className="text-xl font-semibold mb-3 flex items-center gap-2">
                  <Users className="h-5 w-5" /> {t("home.yourGroups")}
                </h2>
                <div className="grid gap-3">
                  {tenants.map((tenant) => (
                    <div
                      key={tenant.id}
                      onClick={() => (window.location.href = `/t/${tenant.id}`)}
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
                    </div>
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
        )}
      </div>
    </div>
  );
}
