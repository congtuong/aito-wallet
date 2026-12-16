"use client";

import { useLayoutEffect, useRef, useState } from "react";
import {
  User,
  Info,
  Landmark,
  Webhook,
  CheckCircle2,
  CircleAlert,
  BellRing,
} from "lucide-react";
import { useAuth } from "@/components/cash-out/context/auth";
import { useLocale } from "@/components/members/context/locale-context";
import { PageHero } from "@/components/layouts/PageHero";
import { CollapsibleSettingCard } from "@/components/settings/CollapsibleSettingCard";
import { AccountInfoForm } from "@/components/settings/profile/AccountInfoForm";
import { AccountDetailsCard } from "@/components/settings/profile/AccountDetailsCard";
import { BankConfigForm } from "@/components/settings/profile/BankConfigForm";
import { NotificationPreferencesCard } from "@/components/settings/profile/NotificationPreferencesCard";
import { WebhookConfigForm } from "@/components/settings/profile/WebhookConfigForm";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { E } from "@/lib/motion/tokens";

export default function ProfilePage() {
  const { user } = useAuth();
  const { t } = useLocale();

  // Accordion state
  const [openSection, setOpenSection] = useState<string | null>("account");

  // Dynamic live summaries
  const [bankSummary, setBankSummary] = useState("");
  const [isBankConfigured, setIsBankConfigured] = useState(false);
  const [isWebhookConfigured, setIsWebhookConfigured] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!containerRef.current) return;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.from(".animate-item", {
          opacity: 0,
          y: 20,
          stagger: 0.1,
          duration: 0.4,
          ease: E.quart,
        });
      }, containerRef);
      return () => ctx.revert();
    });
  }, []);

  const toggleSection = (section: string) => {
    setOpenSection(openSection === section ? null : section);
  };

  if (!user) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">{t("profile.loading")}</p>
      </div>
    );
  }

  // Summary renderers
  const renderAccountSummary = () => {
    if (!user.name && !user.email) return null;
    return (
      <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 px-3 py-1 rounded-full max-w-[240px] truncate border border-border/40">
        {user.name || "—"}, {user.email || "—"}
      </span>
    );
  };

  const renderDetailsSummary = () => {
    return (
      <span className="hidden md:inline-flex flex-col gap-0.5 text-xs text-muted-foreground bg-muted/60 px-3 py-1.5 rounded-lg border border-border/40">
        <span>
          {t("profile.summary.id")}: {user.id.slice(0, 8)}...
        </span>
        {user.created_at ? (
          <span>
            {t("profile.summary.joined")}{" "}
            {new Date(user.created_at).toLocaleDateString()}
          </span>
        ) : null}
      </span>
    );
  };

  const renderBankSummary = () => {
    return (
      <div className="flex items-center gap-2">
        {isBankConfigured ? (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-primary bg-primary/10 px-3 py-1 rounded-full border border-primary/20">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {bankSummary}
          </span>
        ) : (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-foreground bg-signal-warning-muted px-3 py-1 rounded-full border border-signal-warning/20">
            <CircleAlert
              className="h-3.5 w-3.5 shrink-0 text-signal-warning"
              aria-hidden="true"
            />
            {t("profile.bank.notConfigured")}
          </span>
        )}
      </div>
    );
  };

  const renderWebhookSummary = () => {
    return (
      <div className="flex items-center gap-2">
        {isWebhookConfigured ? (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-primary bg-primary/10 px-3 py-1 rounded-full border border-primary/20">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {t("profile.bank.configured")}
          </span>
        ) : (
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground bg-muted/60 px-3 py-1 rounded-full border border-border/40">
            {t("profile.bank.notConfigured")}
          </span>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      <PageHero
        icon={<User className="h-5 w-5" />}
        title={t("profile.title")}
        subtitle={t("profile.subtitle")}
      />

      <div ref={containerRef} className="w-full space-y-4">
        {/* Account Information Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="account"
            isOpen={openSection === "account"}
            onToggle={() => toggleSection("account")}
            title={t("profile.accountInfo.title")}
            description={t("profile.accountInfo.desc")}
            icon={User}
            summary={renderAccountSummary()}
          >
            <AccountInfoForm
              initialName={user.name || ""}
              initialEmail={user.email || ""}
              initialPhone={user.phone || ""}
              t={t}
            />
          </CollapsibleSettingCard>
        </div>

        {/* Account Details Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="details"
            isOpen={openSection === "details"}
            onToggle={() => toggleSection("details")}
            title={t("profile.details.title")}
            description={t("profile.details.desc")}
            icon={Info}
            summary={renderDetailsSummary()}
          >
            <AccountDetailsCard
              userId={user.id}
              userCreatedAt={user.created_at || ""}
              t={t}
            />
          </CollapsibleSettingCard>
        </div>

        {/* Bank Configuration Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="bank"
            isOpen={openSection === "bank"}
            onToggle={() => toggleSection("bank")}
            title={t("profile.bank.title")}
            description={t("profile.bank.desc")}
            icon={Landmark}
            summary={renderBankSummary()}
          >
            <BankConfigForm
              t={t}
              onConfigChange={(isConfigured, details) => {
                setIsBankConfigured(isConfigured);
                setBankSummary(details);
              }}
            />
          </CollapsibleSettingCard>
        </div>

        {/* Notification Channels Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="notifications"
            isOpen={openSection === "notifications"}
            onToggle={() => toggleSection("notifications")}
            title={t("profile.notifications.title")}
            description={t("profile.notifications.desc")}
            icon={BellRing}
            tone="violet"
          >
            <NotificationPreferencesCard t={t} />
          </CollapsibleSettingCard>
        </div>

        {/* Webhook Configuration Card */}
        <div className="animate-item">
          <CollapsibleSettingCard
            id="webhook"
            isOpen={openSection === "webhook"}
            onToggle={() => toggleSection("webhook")}
            title={t("profile.webhook.title")}
            description={t("profile.webhook.desc")}
            icon={Webhook}
            summary={renderWebhookSummary()}
          >
            <WebhookConfigForm
              userId={user.id}
              t={t}
              onConfigChange={(isConfigured) => {
                setIsWebhookConfigured(isConfigured);
              }}
            />
          </CollapsibleSettingCard>
        </div>
      </div>
    </div>
  );
}
