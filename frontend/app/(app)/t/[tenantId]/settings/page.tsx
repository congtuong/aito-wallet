"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { toast } from "sonner";
import { Settings, Building2, Key, Bot, Send, ShieldAlert } from "lucide-react";
import { tenantApi, memberApi } from "@/lib/api";
import type {
  TenantResponse,
  AISettings,
  AIProvider,
  TelegramStatusResponse,
  MemberResponse,
} from "@/lib/types";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { CollapsibleSettingCard } from "@/components/settings/CollapsibleSettingCard";
import { GroupInfoForm } from "@/components/settings/group/GroupInfoForm";
import { InvitePinForm } from "@/components/settings/group/InvitePinForm";
import { AiSettingsForm } from "@/components/settings/group/AiSettingsForm";
import { TelegramSettingsForm } from "@/components/settings/group/TelegramSettingsForm";
import { DangerZoneForm } from "@/components/settings/group/DangerZoneForm";
import gsap from "gsap";

export default function SettingsPage() {
  const params = useParams();
  const { t } = useLocale();
  const { user, isLoading: isAuthLoading } = useAuth();
  const tenantId = params.tenantId as string;

  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [tenantName, setTenantName] = useState("");
  const [isLoading, setIsLoading] = useState(true);

  // AI Summary state
  const [aiSettings, setAiSettings] = useState<AISettings | null>(null);
  const [selectedProvider, setSelectedProvider] =
    useState<AIProvider>("gemini");

  // Telegram Summary state
  const [telegramStatus, setTelegramStatus] =
    useState<TelegramStatusResponse | null>(null);

  // Accordion state
  const [openSection, setOpenSection] = useState<string | null>("group");

  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  const currentTenantMember = findCurrentTenantMember(members, user?.id);
  const canManageTenantPin =
    currentTenantMember?.role === "owner" ||
    currentTenantMember?.role === "admin";
  const isCardAnimationReady = !isLoading && !isAuthLoading;

  useEffect(() => {
    async function loadTenant() {
      try {
        setIsLoading(true);
        const [tenantData, membersData] = await Promise.all([
          tenantApi.get(tenantId),
          memberApi.list(tenantId),
        ]);
        setTenant(tenantData);
        setTenantName(tenantData.name);
        setMembers(membersData.items);
      } catch (error) {
        console.error("Failed to load tenant:", error);
        toast.error(t("settings.toast.loadFailed"));
      } finally {
        setIsLoading(false);
      }
    }

    loadTenant();
  }, [tenantId, t]);

  useEffect(() => {
    if (
      !containerRef.current ||
      !tenant ||
      !isCardAnimationReady ||
      hasAnimated.current
    ) {
      return;
    }

    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ".animate-header",
        { y: -20, opacity: 0 },
        {
          y: 0,
          opacity: 1,
          duration: 0.6,
          ease: "power3.out",
          clearProps: "opacity,transform",
        },
      );
      gsap.fromTo(
        ".animate-item",
        { opacity: 0, y: 20 },
        {
          opacity: 1,
          y: 0,
          stagger: 0.1,
          duration: 0.4,
          ease: "power2.out",
          delay: 0.2,
          clearProps: "opacity,transform",
        },
      );
    }, containerRef);
    return () => ctx.revert();
  }, [isCardAnimationReady, tenant]);

  const toggleSection = (section: string) => {
    setOpenSection(openSection === section ? null : section);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">{t("settings.loading")}</p>
      </div>
    );
  }

  // Summary helper renderers
  const renderGroupSummary = () => {
    if (!tenant) return null;
    return (
      <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40 max-w-[240px] truncate">
        {tenantName || "—"} • Invite: {tenant.invite_code || "—"}
      </span>
    );
  };

  const renderPinSummary = () => {
    const hasPin = tenant?.has_pin;
    return (
      <div className="flex items-center gap-2">
        {hasPin ? (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 dark:bg-emerald-500/20 px-3 py-1 rounded-full border border-emerald-500/20">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
            {t("settings.pin.enabled")}
          </span>
        ) : (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-amber-600 dark:text-amber-400 bg-amber-500/10 dark:bg-amber-500/20 px-3 py-1 rounded-full border border-amber-500/20">
            <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
            {t("settings.pin.disabled")}
          </span>
        )}
      </div>
    );
  };

  const renderAISummary = () => {
    const isCustom = aiSettings?.has_custom_key;
    const providerLabel =
      selectedProvider === "gemini"
        ? "Google Gemini"
        : selectedProvider === "openai"
          ? "OpenAI"
          : selectedProvider === "anthropic"
            ? "Anthropic"
            : "OpenRouter";
    return (
      <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40">
        {providerLabel} •{" "}
        {isCustom ? t("settings.ai.hasCustom") : t("settings.ai.usingSystem")}
      </span>
    );
  };

  const renderTelegramSummary = () => {
    const isLinked = telegramStatus?.is_linked;
    return (
      <div className="flex items-center gap-2">
        {isLinked ? (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 dark:bg-emerald-500/20 px-3 py-1 rounded-full border border-emerald-500/20">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
            {t("settings.telegram.linked")}
          </span>
        ) : (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40">
            {t("settings.telegram.notLinked")}
          </span>
        )}
      </div>
    );
  };

  const renderDangerSummary = () => {
    return (
      <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-rose-600 dark:text-rose-400 bg-rose-500/10 dark:bg-rose-500/20 px-3 py-1 rounded-full border border-rose-500/20">
        {t("settings.danger.title")}
      </span>
    );
  };

  return (
    <div ref={containerRef} className="space-y-10 pb-12">
      {/* Premium Hero Card */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="flex items-center gap-6">
          <div className="h-16 w-16 shrink-0 rounded-2xl bg-primary/10 flex items-center justify-center text-primary shadow-inner">
            <Settings className="h-8 w-8" />
          </div>
          <div className="space-y-1">
            <h1 className="text-4xl font-heading font-black tracking-tight text-foreground">
              {t("settings.hero.title")}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {t("settings.hero.subtitle")}
            </p>
          </div>
        </div>
      </div>

      <div className="space-y-6">
        {/* Group Information Card */}
        {tenant && (
          <div className="animate-item">
            <CollapsibleSettingCard
              id="group"
              isOpen={openSection === "group"}
              onToggle={() => toggleSection("group")}
              title={t("settings.group.title")}
              description={t("settings.group.desc")}
              icon={Building2}
              summary={renderGroupSummary()}
            >
              <GroupInfoForm
                tenant={tenant}
                tenantId={tenantId}
                onNameUpdate={setTenantName}
              />
            </CollapsibleSettingCard>
          </div>
        )}

        {/* Invite PIN Protection Card */}
        {canManageTenantPin && tenant && (
          <div className="animate-item">
            <CollapsibleSettingCard
              id="pin"
              isOpen={openSection === "pin"}
              onToggle={() => toggleSection("pin")}
              title={t("settings.pin.title")}
              description={t("settings.pin.desc")}
              icon={Key}
              summary={renderPinSummary()}
            >
              <InvitePinForm
                tenant={tenant}
                tenantId={tenantId}
                onPinUpdate={setTenant}
              />
            </CollapsibleSettingCard>
          </div>
        )}

        {/* AI Settings Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="ai"
            isOpen={openSection === "ai"}
            onToggle={() => toggleSection("ai")}
            title={t("settings.ai.title")}
            description={t("settings.ai.desc")}
            icon={Bot}
            summary={renderAISummary()}
          >
            <AiSettingsForm
              onConfigChange={(settings, activeProvider) => {
                setAiSettings(settings);
                setSelectedProvider(activeProvider);
              }}
            />
          </CollapsibleSettingCard>
        </div>

        {/* Telegram Integration Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="telegram"
            isOpen={openSection === "telegram"}
            onToggle={() => toggleSection("telegram")}
            title={t("settings.telegram.title")}
            description={t("settings.telegram.desc")}
            icon={Send}
            summary={renderTelegramSummary()}
          >
            <TelegramSettingsForm
              tenantId={tenantId}
              onStatusChange={setTelegramStatus}
            />
          </CollapsibleSettingCard>
        </div>

        {/* Danger Zone Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="danger"
            isOpen={openSection === "danger"}
            onToggle={() => toggleSection("danger")}
            title={t("settings.danger.title")}
            description={t("settings.danger.desc")}
            icon={ShieldAlert}
            summary={renderDangerSummary()}
            isDestructive={true}
          >
            <DangerZoneForm
              tenantId={tenantId}
              currentTenantMember={currentTenantMember}
            />
          </CollapsibleSettingCard>
        </div>
      </div>
    </div>
  );
}
