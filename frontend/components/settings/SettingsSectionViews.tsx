"use client";
import { Building2, Key, KeyRound, Bot, Send, ShieldAlert } from "lucide-react";
import { CollapsibleSettingCard } from "@/components/settings/CollapsibleSettingCard";
import { GroupInfoForm } from "@/components/settings/group/GroupInfoForm";
import { InvitePinForm } from "@/components/settings/group/InvitePinForm";
import { MyPinForm } from "@/components/settings/group/MyPinForm";
import { AiSettingsForm } from "@/components/settings/group/AiSettingsForm";
import { TelegramSettingsForm } from "@/components/settings/group/TelegramSettingsForm";
import { TelegramGroupLinkForm } from "@/components/settings/group/TelegramGroupLinkForm";
import { DangerZoneForm } from "@/components/settings/group/DangerZoneForm";
import { useLocale } from "@/components/members/context/locale-context";
import type { TenantResponse } from "@/components/settings/types/tenant";
import type { AISettings, AIProvider } from "@/components/settings/types/ai-settings";
import type { TelegramStatusResponse } from "@/components/settings/types/telegram";
import type { MemberResponse } from "@/components/members/types/member";

// Shared props for the four section views.
export interface SettingsSectionProps {
  tenantId: string;
  tenant: TenantResponse | null;
  members: MemberResponse[];
  currentTenantMember: MemberResponse | null;
  openSection: string | null;
  onToggle: (section: string) => void;
  tenantName: string;
  setTenantName: (name: string) => void;
  setTenant: (t: TenantResponse) => void;
  aiSettings: AISettings | null;
  setAiSettings: (s: AISettings | null) => void;
  selectedProvider: AIProvider;
  setSelectedProvider: (p: AIProvider) => void;
  telegramStatus: TelegramStatusResponse | null;
  setTelegramStatus: (s: TelegramStatusResponse | null) => void;
  /** Re-reads the member list — the caller's own PIN state lives on the
   *  member row, so the card follows the refreshed state. */
  refreshMembers?: () => Promise<void>;
}

export function SettingsGroupView(props: SettingsSectionProps) {
  const { t } = useLocale();
  const { tenant, tenantId, openSection, onToggle, tenantName, setTenantName, setTenant, members, currentTenantMember, refreshMembers } = props;
  const canManageTenantPin =
    currentTenantMember?.role === "owner" ||
    currentTenantMember?.role === "admin";
  // The caller's own row carries the PIN marker: `pin_hash` is non-null
  // exactly when the member has a PIN set.
  const hasMyPin = currentTenantMember?.pin_hash != null;

  return (
    <>
      {tenant && (
        <div className="animate-item">
          <CollapsibleSettingCard
            id="group"
            isOpen={openSection === "group"}
            onToggle={() => onToggle("group")}
            title={t("settings.group.title")}
            description={t("settings.group.desc")}
            icon={Building2}
            tone="primary"
            summary={
              <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40 max-w-[240px] truncate">
                {tenantName || "—"} • Invite: {tenant.invite_code || "—"}
              </span>
            }
          >
            <GroupInfoForm
              tenant={tenant}
              tenantId={tenantId}
              onNameUpdate={setTenantName}
            />
          </CollapsibleSettingCard>
        </div>
      )}
      {canManageTenantPin && tenant && (
        <div className="animate-item">
          <CollapsibleSettingCard
            id="pin"
            isOpen={openSection === "pin"}
            onToggle={() => onToggle("pin")}
            title={t("settings.pin.title")}
            description={t("settings.pin.desc")}
            icon={Key}
            tone="amber"
            summary={
              <span
                className={`hidden md:inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1 rounded-full border ${tenant.has_pin ? "text-accent bg-accent/10 border-signal-success/20" : "text-accent bg-accent/10 border-signal-warning/20"}`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${tenant.has_pin ? "bg-signal-success animate-pulse" : "bg-signal-warning"}`}
                />
                {tenant.has_pin ? t("settings.pin.enabled") : t("settings.pin.disabled")}
              </span>
            }
          >
            <InvitePinForm
              tenant={tenant}
              tenantId={tenantId}
              onPinUpdate={setTenant}
            />
          </CollapsibleSettingCard>
        </div>
      )}
      {currentTenantMember && (
        <div className="animate-item">
          <CollapsibleSettingCard
            id="myPin"
            isOpen={openSection === "myPin"}
            onToggle={() => onToggle("myPin")}
            title={t("settings.myPin.title")}
            description={t("settings.myPin.desc")}
            icon={KeyRound}
            tone="accent"
            summary={
              <span
                className={`hidden md:inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1 rounded-full border ${hasMyPin ? "text-accent bg-accent/10 border-signal-success/20" : "text-accent bg-accent/10 border-signal-warning/20"}`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${hasMyPin ? "bg-signal-success animate-pulse" : "bg-signal-warning"}`}
                />
                {hasMyPin
                  ? t("settings.myPin.enabled")
                  : t("settings.myPin.disabled")}
              </span>
            }
          >
            <MyPinForm
              tenantId={tenantId}
              hasPin={hasMyPin}
              onChanged={refreshMembers}
            />
          </CollapsibleSettingCard>
        </div>
      )}
    </>
  );
}

export function SettingsAiView(props: SettingsSectionProps) {
  const { t } = useLocale();
  const { openSection, onToggle, aiSettings, selectedProvider, setAiSettings, setSelectedProvider } = props;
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
    <div className="animate-item">
      <CollapsibleSettingCard
        id="ai"
        isOpen={openSection === "ai"}
        onToggle={() => onToggle("ai")}
        title={t("settings.ai.title")}
        description={t("settings.ai.desc")}
        icon={Bot}
        tone="violet"
        summary={
          <span className="hidden md:inline-block text-xs text-muted-foreground bg-muted/60 dark:bg-muted/30 px-3 py-1 rounded-full border border-border/40">
            {providerLabel} •{" "}
            {isCustom ? t("settings.ai.hasCustom") : t("settings.ai.usingSystem")}
          </span>
        }
      >
        <AiSettingsForm
          onConfigChange={(settings, activeProvider) => {
            setAiSettings(settings);
            setSelectedProvider(activeProvider);
          }}
        />
      </CollapsibleSettingCard>
    </div>
  );
}

export function SettingsTelegramView(props: SettingsSectionProps) {
  const { t } = useLocale();
  const { tenantId, openSection, onToggle, telegramStatus, setTelegramStatus, currentTenantMember } = props;
  const isLinked = telegramStatus?.is_linked;
  const canManageGroup =
    currentTenantMember?.role === "owner" ||
    currentTenantMember?.role === "admin";

  return (
    <div className="animate-item">
      <CollapsibleSettingCard
        id="telegram"
        isOpen={openSection === "telegram"}
        onToggle={() => onToggle("telegram")}
        title={t("settings.telegram.title")}
        description={t("settings.telegram.desc")}
        icon={Send}
        tone="accent"
        summary={
          <span
            className={`hidden md:inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1 rounded-full border ${isLinked ? "text-accent bg-accent/10 border-signal-success/20" : "text-muted-foreground bg-muted/60 dark:bg-muted/30 border-border/40"}`}
          >
            {isLinked && (
              <span className="h-1.5 w-1.5 rounded-full bg-signal-success animate-pulse" />
            )}
            {isLinked ? t("settings.telegram.linked") : t("settings.telegram.notLinked")}
          </span>
        }
      >
        <TelegramSettingsForm
          tenantId={tenantId}
          onStatusChange={setTelegramStatus}
        />
        {canManageGroup && (
          <div className="mt-6 pt-6 border-t border-border/40">
            <TelegramGroupLinkForm tenantId={tenantId} />
          </div>
        )}
      </CollapsibleSettingCard>
    </div>
  );
}

export function SettingsDangerView(props: SettingsSectionProps) {
  const { t } = useLocale();
  const { tenantId, openSection, onToggle, currentTenantMember } = props;

  return (
    <div className="animate-item">
      <CollapsibleSettingCard
        id="danger"
        isOpen={openSection === "danger"}
        onToggle={() => onToggle("danger")}
        title={t("settings.danger.title")}
        description={t("settings.danger.desc")}
        icon={ShieldAlert}
        summary={
          <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-destructive bg-destructive/10 px-3 py-1 rounded-full border border-destructive/20">
            {t("settings.danger.title")}
          </span>
        }
        isDestructive={true}
      >
        <DangerZoneForm
          tenantId={tenantId}
          currentTenantMember={currentTenantMember}
        />
      </CollapsibleSettingCard>
    </div>
  );
}
