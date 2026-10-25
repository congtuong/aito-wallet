"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { toast } from "sonner";
import { Settings } from "lucide-react";
import { tenantApi } from "@/components/settings/api/tenant";
import { memberApi } from "@/components/members/api/member";
import type { TenantResponse } from "@/components/settings/types/tenant";
import type {
  AISettings,
  AIProvider,
} from "@/components/settings/types/ai-settings";
import type { TelegramStatusResponse } from "@/components/settings/types/telegram";
import type { MemberResponse } from "@/components/members/types/member";
import { useLocale } from "@/components/members/context/locale-context";
import { useAuth } from "@/components/cash-out/context/auth";
import { findCurrentTenantMember } from "@/components/cash-out/helpers/tenant-member";
import {
  SettingsGroupView,
  SettingsAiView,
  SettingsTelegramView,
  SettingsDangerView,
} from "@/components/settings/SettingsSectionViews";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { E } from "@/lib/motion/tokens";

/** The member list is paginated; the caller's own row must be in it for
 *  the "My PIN" card to know whether a PIN is set. */
const MEMBERS_PAGE_SIZE = 100;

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
          memberApi.list(tenantId, 1, MEMBERS_PAGE_SIZE),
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

  // Re-read the member list after the caller changes their own PIN — the
  // member row carries the PIN marker, so the card's summary follows it.
  const refreshMembers = useCallback(async () => {
    try {
      const membersData = await memberApi.list(tenantId, 1, MEMBERS_PAGE_SIZE);
      setMembers(membersData.items);
    } catch (error) {
      console.error("Failed to refresh members:", error);
    }
  }, [tenantId]);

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
    return whenMotionAllowed(() => {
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
            ease: E.quart,
            delay: 0.2,
            clearProps: "opacity,transform",
          },
        );
      }, containerRef);
      return () => ctx.revert();
    });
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

  // Bundle state + handlers into one object passed to each section view.
  const sectionProps = {
    tenantId,
    tenant,
    members,
    currentTenantMember,
    openSection,
    onToggle: toggleSection,
    tenantName,
    setTenantName,
    setTenant,
    aiSettings,
    setAiSettings,
    selectedProvider,
    setSelectedProvider,
    telegramStatus,
    setTelegramStatus,
    refreshMembers,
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
        <SettingsGroupView {...sectionProps} />
        <SettingsAiView {...sectionProps} />
        <SettingsTelegramView {...sectionProps} />
        <SettingsDangerView {...sectionProps} />
      </div>
    </div>
  );
}
