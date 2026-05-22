"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { Copy, Trash2, LogOut, Key, Send, Settings } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PinInput } from "@/components/ui/pin-input";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { tenantApi, aiSettingsApi, telegramApi, memberApi } from "@/lib/api";
import type {
  TenantResponse,
  TenantUpdate,
  AISettings,
  AIProvider,
  AISettingsUpdate,
  TelegramStatusResponse,
  MemberResponse,
} from "@/lib/types";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import gsap from "gsap";

export default function SettingsPage() {
  const params = useParams();
  const router = useRouter();
  const { t } = useLocale();
  const { user, isLoading: isAuthLoading } = useAuth();
  const tenantId = params.tenantId as string;

  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [name, setName] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  // Invite PIN state
  const [invitePin, setInvitePin] = useState("");
  const [isSavingPin, setIsSavingPin] = useState(false);

  // AI Settings state
  const [aiSettings, setAiSettings] = useState<AISettings | null>(null);
  const [selectedProvider, setSelectedProvider] =
    useState<AIProvider>("gemini");
  const [apiKey, setApiKey] = useState("");
  const [isSavingAi, setIsSavingAi] = useState(false);

  // Telegram Integration state
  const [telegramStatus, setTelegramStatus] =
    useState<TelegramStatusResponse | null>(null);
  const [isLinkingTelegram, setIsLinkingTelegram] = useState(false);

  const cardsRef = useRef<HTMLDivElement>(null);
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
        setName(tenantData.name);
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
    async function loadAISettings() {
      try {
        const data = await aiSettingsApi.get();
        setAiSettings(data);
        setSelectedProvider(data.provider);
        setApiKey("");
      } catch (error) {
        console.error("Failed to load AI settings:", error);
      }
    }

    loadAISettings();
  }, []);

  useEffect(() => {
    async function loadTelegramStatus() {
      try {
        const status = await telegramApi.getStatus(tenantId);
        setTelegramStatus(status);
      } catch (error) {
        console.error("Failed to load telegram status:", error);
      }
    }

    loadTelegramStatus();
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

    const cardElements = Array.from(cardsRef.current?.children ?? []);

    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        ".animate-header",
        {
          y: -20,
          opacity: 0,
        },
        {
          y: 0,
          opacity: 1,
          duration: 0.6,
          ease: "power3.out",
          clearProps: "opacity,transform",
        },
      );
      gsap.fromTo(
        cardElements,
        {
          opacity: 0,
          y: 20,
        },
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

  async function handleUpdateName() {
    if (!name.trim()) {
      toast.error(t("settings.toast.nameEmpty"));
      return;
    }

    try {
      setIsSaving(true);
      const update: TenantUpdate = { name };
      const updated = await tenantApi.update(tenantId, update);
      setTenant(updated);
      toast.success(t("settings.toast.nameUpdated"));
    } catch (error) {
      console.error("Failed to update tenant:", error);
      toast.error(t("settings.toast.nameUpdateFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSetPin() {
    if (
      !invitePin.trim() ||
      invitePin.length !== 4 ||
      !/^\d+$/.test(invitePin)
    ) {
      toast.error(t("home.pinHelp"));
      return;
    }

    try {
      setIsSavingPin(true);
      const updated = await tenantApi.setPin(tenantId, invitePin);
      setTenant(updated);
      setInvitePin("");
      toast.success(t("settings.toast.pinSaved"));
    } catch (error) {
      console.error("Failed to set invite PIN:", error);
      toast.error(t("settings.toast.pinSaveFailed"));
    } finally {
      setIsSavingPin(false);
    }
  }

  async function handleRemovePin() {
    try {
      setIsSavingPin(true);
      const updated = await tenantApi.removePin(tenantId);
      setTenant(updated);
      toast.success(t("settings.toast.pinRemoved"));
    } catch (error) {
      console.error("Failed to remove invite PIN:", error);
      toast.error(t("settings.toast.pinRemoveFailed"));
    } finally {
      setIsSavingPin(false);
    }
  }

  async function handleResetPin() {
    const randomPin = Math.floor(1000 + Math.random() * 9000).toString();
    try {
      setIsSavingPin(true);
      const updated = await tenantApi.setPin(tenantId, randomPin);
      setTenant(updated);
      toast.success(
        t("settings.toast.pinResetSuccess", { pin: randomPin }) ||
          `Invite PIN reset successfully to: ${randomPin}`,
      );
    } catch (error) {
      console.error("Failed to reset invite PIN:", error);
      toast.error(
        t("settings.toast.pinResetFailed") || "Failed to reset invite PIN",
      );
    } finally {
      setIsSavingPin(false);
    }
  }

  async function handleCopyInviteCode() {
    if (!tenant?.invite_code) return;

    try {
      await navigator.clipboard.writeText(tenant.invite_code);
      toast.success(t("settings.toast.inviteCopied"));
    } catch (error) {
      console.error("Failed to copy invite code:", error);
      toast.error(t("settings.toast.inviteCopyFailed"));
    }
  }

  async function handleLeaveGroup() {
    if (!confirm(t("settings.confirm.leave"))) {
      return;
    }

    try {
      await tenantApi.leave(tenantId);
      toast.success(t("settings.toast.leftGroup"));
      router.push("/init");
    } catch (error) {
      console.error("Failed to leave group:", error);
      toast.error(t("settings.toast.leaveFailed"));
    }
  }

  async function handleDeleteGroup() {
    if (!confirm(t("settings.confirm.deleteGroup"))) {
      return;
    }

    if (!confirm(t("settings.confirm.deleteGroup2"))) {
      return;
    }

    try {
      await tenantApi.delete(tenantId);
      toast.success(t("settings.toast.groupDeleted"));
      router.push("/init");
    } catch (error) {
      console.error("Failed to delete group:", error);
      toast.error(t("settings.toast.deleteGroupFailed"));
    }
  }

  async function handleSaveAISettings() {
    if (!apiKey.trim()) {
      toast.error(t("settings.toast.aiKeyRequired"));
      return;
    }

    try {
      setIsSavingAi(true);
      const update: AISettingsUpdate = {
        provider: selectedProvider,
        api_key: apiKey,
      };
      const updated = await aiSettingsApi.update(update);
      setAiSettings(updated);
      setApiKey("");
      toast.success(t("settings.toast.aiSaved"));
    } catch (error) {
      console.error("Failed to save AI settings:", error);
      toast.error(t("settings.toast.aiSaveFailed"));
    } finally {
      setIsSavingAi(false);
    }
  }

  async function handleDeleteApiKey() {
    try {
      setIsSavingAi(true);
      await aiSettingsApi.delete(selectedProvider);
      setAiSettings(null);
      setApiKey("");
      toast.success(t("settings.toast.aiDeleted"));
    } catch (error) {
      console.error("Failed to delete API key:", error);
      toast.error(t("settings.toast.aiDeleteFailed"));
    } finally {
      setIsSavingAi(false);
    }
  }

  async function handleConnectTelegram() {
    try {
      setIsLinkingTelegram(true);
      const { token, bot_username } = await telegramApi.getLinkToken(tenantId);

      const link = `https://t.me/${bot_username}?start=${token}`;
      window.open(link, "_blank");

      toast.info("Đang chuyển hướng đến Telegram...");
    } catch (error) {
      console.error("Failed to get telegram link token:", error);
      toast.error(t("settings.toast.telegramLinkFailed"));
    } finally {
      setIsLinkingTelegram(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">{t("settings.loading")}</p>
      </div>
    );
  }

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

      <div ref={cardsRef} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>{t("settings.group.title")}</CardTitle>
            <CardDescription>{t("settings.group.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="name" className="text-sm font-medium">
                {t("settings.group.name")}
              </label>
              <div className="flex gap-2">
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder={t("settings.group.namePlaceholder")}
                />
                <Button onClick={handleUpdateName} disabled={isSaving}>
                  {isSaving
                    ? t("settings.common.saving")
                    : t("settings.common.save")}
                </Button>
              </div>
            </div>

            <Separator />

            <div className="space-y-2">
              <label className="text-sm font-medium">
                {t("settings.group.inviteCode")}
              </label>
              <div className="flex gap-2">
                <Input
                  value={tenant?.invite_code || ""}
                  readOnly
                  className="font-mono"
                />
                <Button onClick={handleCopyInviteCode} variant="outline">
                  <Copy className="h-4 w-4" />
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                {t("settings.group.inviteHelp")}
              </p>
            </div>
          </CardContent>
        </Card>

        {canManageTenantPin && (
          <Card className="hover:shadow-md transition-all duration-200">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Key className="h-5 w-5 text-primary" />
                {t("settings.pin.title")}
              </CardTitle>
              <CardDescription>{t("settings.pin.desc")}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 p-4 rounded-xl bg-muted/40 border border-muted/50">
                <div className="space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    {t("settings.pin.status")}
                  </span>
                  <p className="text-sm font-medium">
                    {tenant?.has_pin ? (
                      <span className="text-emerald-500 font-semibold flex items-center gap-1.5">
                        <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                        {t("settings.pin.enabled")}
                      </span>
                    ) : (
                      <span className="text-amber-500 font-semibold flex items-center gap-1.5">
                        <span className="h-2 w-2 rounded-full bg-amber-500" />
                        {t("settings.pin.disabled")}
                      </span>
                    )}
                  </p>
                </div>
                {tenant?.has_pin && (
                  <div className="flex gap-2 shrink-0">
                    <Button
                      onClick={handleResetPin}
                      variant="outline"
                      disabled={isSavingPin}
                    >
                      {t("settings.pin.reset")}
                    </Button>
                    <Button
                      onClick={handleRemovePin}
                      variant="destructive"
                      disabled={isSavingPin}
                    >
                      {t("settings.pin.remove")}
                    </Button>
                  </div>
                )}
              </div>

              <div className="space-y-4">
                <label
                  htmlFor="invitePin"
                  className="block text-center text-sm font-semibold uppercase tracking-wider text-muted-foreground"
                >
                  {t("settings.pin.label")}
                </label>
                <div className="flex justify-center items-center">
                  <PinInput
                    id="invitePin"
                    value={invitePin}
                    onValueChange={setInvitePin}
                    placeholder="••••"
                    className="h-24 w-full max-w-[320px] border-none bg-transparent pl-[0.75em] text-center font-mono text-5xl tracking-[0.75em] transition-all focus:placeholder-transparent focus-visible:border-primary/40 focus-visible:ring-2 focus-visible:ring-primary/30"
                  />
                </div>
                <Button
                  onClick={handleSetPin}
                  disabled={isSavingPin || invitePin.length !== 4}
                  className="h-14 w-full rounded-2xl text-base font-bold md:mx-auto md:max-w-[320px]"
                >
                  {isSavingPin
                    ? t("settings.common.saving")
                    : t("settings.pin.save")}
                </Button>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Key className="h-5 w-5" />
              {t("settings.ai.title")}
            </CardTitle>
            <CardDescription>{t("settings.ai.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="provider">{t("settings.ai.provider")}</Label>
              <Select
                value={selectedProvider}
                onValueChange={(value: AIProvider) =>
                  setSelectedProvider(value)
                }
              >
                <SelectTrigger id="provider">
                  <SelectValue
                    placeholder={t("settings.ai.providerPlaceholder")}
                  />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="gemini">Google Gemini</SelectItem>
                  <SelectItem value="openai">OpenAI (GPT-4)</SelectItem>
                  <SelectItem value="anthropic">Anthropic (Claude)</SelectItem>
                  <SelectItem value="openrouter">OpenRouter</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="apiKey">{t("settings.ai.apiKey")}</Label>
              <Input
                id="apiKey"
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={
                  aiSettings?.has_custom_key
                    ? t("settings.ai.apiKeyMasked")
                    : t("settings.ai.apiKeyPlaceholder")
                }
              />
              <p className="text-xs text-muted-foreground">
                {aiSettings?.has_custom_key
                  ? t("settings.ai.hasCustom")
                  : t("settings.ai.usingSystem")}
              </p>
            </div>

            <div className="flex gap-2">
              <Button
                onClick={handleSaveAISettings}
                disabled={isSavingAi || !apiKey.trim()}
              >
                {isSavingAi
                  ? t("settings.common.saving")
                  : t("settings.common.save")}
              </Button>
              {aiSettings?.has_custom_key && (
                <Button
                  onClick={handleDeleteApiKey}
                  variant="outline"
                  disabled={isSavingAi}
                >
                  {t("settings.ai.deleteKey")}
                </Button>
              )}
            </div>

            <Separator />

            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs text-muted-foreground">
                <strong className="text-foreground">
                  {t("settings.ai.noteTitle")}
                </strong>{" "}
                {t("settings.ai.noteBody")}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Send className="h-5 w-5" />
              {t("settings.telegram.title")}
            </CardTitle>
            <CardDescription>{t("settings.telegram.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium">
                  {t("settings.telegram.status")}
                </p>
                {telegramStatus?.is_linked ? (
                  <p className="text-sm text-emerald-600 dark:text-emerald-400 font-medium">
                    {t("settings.telegram.linked")} ✅
                  </p>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {t("settings.telegram.notLinked")} ❌
                  </p>
                )}
              </div>
              <Button
                onClick={handleConnectTelegram}
                disabled={isLinkingTelegram}
                variant={telegramStatus?.is_linked ? "outline" : "default"}
              >
                {telegramStatus?.is_linked
                  ? t("settings.telegram.reconnect")
                  : t("settings.telegram.connect")}
              </Button>
            </div>

            {telegramStatus?.is_linked && (
              <div className="text-xs text-muted-foreground bg-muted p-2 rounded">
                <p>
                  {t("settings.telegram.userId", {
                    id: telegramStatus.telegram_user_id || "",
                  })}
                </p>
              </div>
            )}

            <div className="rounded-lg bg-primary/5 p-3 border border-primary/10">
              <p className="text-xs text-primary leading-tight">
                <strong>{t("settings.telegram.howTitle")}</strong>{" "}
                {t("settings.telegram.howBody")}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card className="border-destructive/50">
          <CardHeader>
            <CardTitle className="text-destructive">
              {t("settings.danger.title")}
            </CardTitle>
            <CardDescription>{t("settings.danger.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium">{t("settings.danger.leaveTitle")}</p>
                <p className="text-sm text-muted-foreground">
                  {t("settings.danger.leaveDesc")}
                </p>
              </div>
              <Button onClick={handleLeaveGroup} variant="outline">
                <LogOut className="mr-2 h-4 w-4" />
                {t("settings.danger.leaveAction")}
              </Button>
            </div>

            <Separator />

            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-destructive">
                  {t("settings.danger.deleteTitle")}
                </p>
                <p className="text-sm text-muted-foreground">
                  {t("settings.danger.deleteDesc")}
                </p>
              </div>
              <Button onClick={handleDeleteGroup} variant="destructive">
                <Trash2 className="mr-2 h-4 w-4" />
                {t("settings.danger.deleteAction")}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
