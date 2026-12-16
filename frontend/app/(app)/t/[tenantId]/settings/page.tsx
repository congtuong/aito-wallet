"use client";

import { useAuth } from "@/components/cash-out/context/auth";
import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { useParams } from "next/navigation";
import { toast } from "sonner";
import { Settings } from "lucide-react";
import { PageHero } from "@/components/layouts/PageHero";
import { tenantApi } from "@/components/settings/api/tenant";
import { memberApi } from "@/components/members/api/member";
import type { TenantResponse } from "@/components/settings/types/tenant";
import type { LLMConfig } from "@/components/settings/types/llm-settings";
import type { TelegramStatusResponse } from "@/components/settings/types/telegram";
import type { MemberResponse } from "@/components/members/types/member";
import { useLocale } from "@/components/members/context/locale-context";
import {
  SettingsGroupView,
  SettingsAiView,
  SettingsTelegramView,
  SettingsDangerView,
} from "@/components/settings/SettingsSectionViews";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E, STAGGER } from "@/lib/motion/tokens";

/** The member list is paginated; the caller's own row must be in it for
 *  the "My PIN" card to know whether a PIN is set. */

export default function SettingsPage() {
  const params = useParams();
  const { t } = useLocale();
  // Keep the latest translator for async error messages without putting `t`
  // in the fetch deps: a locale hydration/toggle must not reload the page.
  const tRef = useRef(t);
  tRef.current = t;
  const { isLoading: isAuthLoading } = useAuth();
  const tenantId = params.tenantId as string;

  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [tenantName, setTenantName] = useState("");
  const [isLoading, setIsLoading] = useState(true);

  // AI Summary state
  const [aiSettings, setAiSettings] = useState<LLMConfig | null>(null);
  const [selectedProvider, setSelectedProvider] = useState("openai");

  // Telegram Summary state
  const [telegramStatus, setTelegramStatus] =
    useState<TelegramStatusResponse | null>(null);

  // Accordion state
  const [openSection, setOpenSection] = useState<string | null>("group");

  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  const currentTenantMember = useCurrentTenantMember(tenantId);
  const isCardAnimationReady = !isLoading && !isAuthLoading;

  useEffect(() => {
    let cancelled = false;
    async function loadTenant() {
      try {
        setIsLoading(true);
        const [tenantData, membersData] = await Promise.all([
          tenantApi.get(tenantId),
          memberApi.listAll(tenantId),
        ]);
        if (cancelled) return;
        setTenant(tenantData);
        setTenantName(tenantData.name);
        setMembers(membersData);
      } catch (error) {
        if (cancelled) return;
        console.error("Failed to load tenant:", error);
        toast.error(tRef.current("settings.toast.loadFailed"));
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    loadTenant();
    return () => {
      cancelled = true;
    };
  }, [tenantId]);

  // Re-read the member list after the caller changes their own PIN — the
  // member row carries the PIN marker, so the card's summary follows it.
  const refreshMembers = useCallback(async () => {
    try {
      const membersData = await memberApi.listAll(tenantId);
      setMembers(membersData);
    } catch (error) {
      console.error("Failed to refresh members:", error);
    }
  }, [tenantId]);

  useLayoutEffect(() => {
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
            duration: D.entrance,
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
            stagger: STAGGER,
            duration: D.layout,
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
      <PageHero
        className="animate-header"
        icon={<Settings className="h-5 w-5" />}
        title={t("settings.hero.title")}
        subtitle={t("settings.hero.subtitle")}
      />

      <div className="space-y-6">
        <SettingsGroupView {...sectionProps} />
        <SettingsAiView {...sectionProps} />
        <SettingsTelegramView {...sectionProps} />
        <SettingsDangerView {...sectionProps} />
      </div>
    </div>
  );
}
