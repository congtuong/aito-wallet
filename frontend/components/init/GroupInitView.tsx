"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { Trophy, Users, ArrowRight, Loader2, Plus, LogIn } from "lucide-react";
import { toast } from "sonner";
import { tenantApi } from "@/lib/api";
import { clearLastTenantId, getLastTenantId } from "@/lib/storage";
import type { TenantListResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { CollapsibleSettingCard } from "@/components/settings/CollapsibleSettingCard";
import { Card, CardContent } from "@/components/ui/card";
import { E } from "@/lib/motion/tokens";

export function GroupInitView() {
  const router = useRouter();
  const { user } = useAuth();
  const { t } = useLocale();
  const [tenants, setTenants] = useState<TenantListResponse[]>([]);
  const [isLoadingTenants, setIsLoadingTenants] = useState(true);
  const [newTenantName, setNewTenantName] = useState("");
  const [groupPin, setGroupPin] = useState("");
  const [isCreating, setIsCreating] = useState(false);
  const [shareLink, setShareLink] = useState("");

  // Accordion state: default open determined on tenants fetch
  const [openSection, setOpenSection] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  useEffect(() => {
    let isMounted = true;

    tenantApi
      .list()
      .then((items) => {
        if (!isMounted) return;
        setTenants(items);

        // Auto-select open section based on groups count
        if (items.length > 0) {
          setOpenSection("list");
        } else {
          setOpenSection("create");
        }

        const tenantIds = new Set(items.map((tenant) => tenant.id));
        const storedTenantId = getLastTenantId();

        if (storedTenantId && !tenantIds.has(storedTenantId)) {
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
  }, [t]);

  useEffect(() => {
    if (!containerRef.current || isLoadingTenants || hasAnimated.current) return;

    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ".animate-header",
        { y: -20, opacity: 0 },
        {
          y: 0,
          opacity: 1,
          duration: 0.6,
          ease: E.expo,
          clearProps: "opacity,transform",
        }
      );
      gsap.fromTo(
        ".animate-item",
        { opacity: 0, y: 20 },
        {
          opacity: 1,
          y: 0,
          stagger: 0.1,
          duration: 0.4,
          ease: E.quart,
          delay: 0.2,
          clearProps: "opacity,transform",
        }
      );
    }, containerRef);
    return () => ctx.revert();
  }, [isLoadingTenants]);

  async function handleCreateTenant(e: React.FormEvent) {
    e.preventDefault();
    if (!newTenantName.trim()) return;
    if (groupPin.length > 0 && groupPin.length !== 6) {
      toast.error(t("home.pinHelp") || "PIN must be exactly 6 digits");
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

  const toggleSection = (section: string) => {
    setOpenSection(openSection === section ? null : section);
  };

  if (isLoadingTenants) {
    return (
      <div className="flex justify-center py-24">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  // Summaries
  const renderListSummary = () => {
    if (tenants.length === 0) return null;
    return (
      <span className="hidden md:inline-block text-xs font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 dark:bg-emerald-500/20 px-3 py-1 rounded-full border border-emerald-500/20">
        {tenants.length} {t("home.yourGroups").toLowerCase()}
      </span>
    );
  };

  const renderCreateSummary = () => {
    if (!newTenantName.trim()) return null;
    return (
      <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40 max-w-[200px] truncate">
        {newTenantName} {groupPin ? `• PIN: ${groupPin}` : ""}
      </span>
    );
  };

  return (
    <div ref={containerRef} className="max-w-5xl mx-auto px-4 py-8 space-y-10 pb-12">
      {/* Premium Hero Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="flex items-center gap-6">
          <div className="h-16 w-16 shrink-0 rounded-2xl bg-primary/10 flex items-center justify-center text-primary shadow-inner">
            <Trophy className="h-8 w-8" />
          </div>
          <div className="space-y-1">
            <h1 className="text-4xl font-heading font-black tracking-tight text-foreground">
              {t("home.title")}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {t("home.hello", { name: user?.name ?? "" })}
            </p>
          </div>
        </div>
        <Button variant="outline" onClick={() => router.push("/")}>
          {t("home.backToLanding")}
        </Button>
      </div>

      <div className="space-y-6">
        {/* Your Groups Card */}
        {tenants.length > 0 && (
          <div className="animate-item">
            <CollapsibleSettingCard
              id="list"
              isOpen={openSection === "list"}
              onToggle={() => toggleSection("list")}
              title={t("home.yourGroups")}
              description={t("home.yourGroupsDesc") || "Access and manage all badminton groups you belong to."}
              icon={Users}
              summary={renderListSummary()}
            >
              <div className="grid gap-3">
                {tenants.map((tenant) => (
                  <button
                    key={tenant.id}
                    type="button"
                    onClick={() => (window.location.href = `/t/${tenant.id}`)}
                    className="text-left w-full group"
                  >
                    <Card className="hover:border-primary/50 transition-all duration-300 cursor-pointer hover:shadow-md hover:-translate-y-0.5">
                      <CardContent className="flex items-center justify-between py-4">
                        <div className="flex items-center gap-3">
                          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 transition-colors group-hover:bg-primary/20">
                            <Trophy className="h-5 w-5 text-primary" />
                          </div>
                          <div>
                            <p className="font-medium">{tenant.name}</p>
                          </div>
                        </div>
                        <ArrowRight className="h-5 w-5 text-muted-foreground transition-transform duration-300 group-hover:translate-x-1 group-hover:text-primary" />
                      </CardContent>
                    </Card>
                  </button>
                ))}
              </div>
            </CollapsibleSettingCard>
          </div>
        )}

        {/* Create Group Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="create"
            isOpen={openSection === "create"}
            onToggle={() => toggleSection("create")}
            title={t("home.createNewGroup")}
            description={t("home.createDesc")}
            icon={Plus}
            summary={renderCreateSummary()}
          >
            <form onSubmit={handleCreateTenant} className="space-y-4">
              <div className="space-y-2">
                <label
                  htmlFor="groupName"
                  className="text-sm font-semibold uppercase tracking-wider text-muted-foreground"
                >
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
                <label
                  htmlFor="groupPin"
                  className="text-sm font-semibold uppercase tracking-wider text-muted-foreground flex items-center justify-between"
                >
                  <span>
                    {t("home.pinLabel")} (
                    {t("settings.pin.placeholder") ? "Optional" : "Tùy chọn"})
                  </span>
                  {groupPin.length > 0 && (
                    <span className="text-xs text-muted-foreground font-mono">
                      {groupPin.length}/6
                    </span>
                  )}
                </label>
                <Input
                  id="groupPin"
                  type="password"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  maxLength={6}
                  placeholder={
                    t("home.pinPlaceholder") || "6-digit PIN (e.g. 123456)"
                  }
                  value={groupPin}
                  onChange={(e) => {
                    const value = e.target.value.replace(/\D/g, "").slice(0, 6);
                    setGroupPin(value);
                  }}
                  disabled={isCreating}
                  className="font-mono text-center tracking-[0.5em] text-lg h-11 max-w-[220px]"
                />
                <p className="text-xs text-muted-foreground">
                  {t("settings.pin.desc") ||
                    "Add an extra layer of security by requiring a 6-digit PIN for new members joining the group."}
                </p>
              </div>

              <Button
                type="submit"
                className="w-full h-11 font-bold"
                disabled={
                  isCreating ||
                  !newTenantName.trim() ||
                  (groupPin.length > 0 && groupPin.length !== 6)
                }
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
          </CollapsibleSettingCard>
        </div>

        {/* Join Group Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="join"
            isOpen={openSection === "join"}
            onToggle={() => toggleSection("join")}
            title={t("home.joinGroup")}
            description={t("home.joinDesc")}
            icon={LogIn}
          >
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const raw = shareLink.trim();
                if (!raw) return;
                // Accept a full share URL or a relative path.
                // /t/<tid>/share?share_token=… is the only valid target.
                let target: string;
                try {
                  const u = new URL(raw, window.location.origin);
                  target = u.pathname + u.search;
                } catch {
                  target = raw.startsWith("/") ? raw : `/${raw}`;
                }
                if (!/^\/t\/[^/]+\/share(\/.*)?$/.test(target.split("?")[0])) {
                  toast.error(t("home.invalidShareLink"));
                  return;
                }
                router.push(target);
              }}
              className="space-y-3"
            >
              <Input
                type="url"
                inputMode="url"
                placeholder={t("home.shareLinkPlaceholder")}
                value={shareLink}
                onChange={(e) => setShareLink(e.target.value)}
                className="h-12"
                data-testid="join-share-link-input"
              />
              <Button
                type="submit"
                variant="outline"
                className="w-full h-12 text-base font-semibold group hover:border-primary/50 transition-colors"
                disabled={!shareLink.trim()}
              >
                {t("home.openShareLink")}
                <ArrowRight className="ml-2 h-4 w-4 transition-transform duration-300 group-hover:translate-x-1 group-hover:text-primary" />
              </Button>
            </form>
          </CollapsibleSettingCard>
        </div>

        {/* No Groups Empty State */}
        {tenants.length === 0 && (
          <div className="animate-item text-center py-12 text-muted-foreground bg-muted/20 rounded-[2rem] border border-dashed border-border">
            <p className="font-semibold">{t("home.noGroups")}</p>
            <p className="text-sm mt-1">{t("home.noGroupsDesc")}</p>
          </div>
        )}
      </div>
    </div>
  );
}
