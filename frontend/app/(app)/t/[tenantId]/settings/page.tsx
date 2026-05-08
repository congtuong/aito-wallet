"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  Copy,
  Trash2,
  LogOut,
  Key,
  Landmark,
  Send,
  Settings,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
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
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  tenantApi,
  aiSettingsApi,
  bankConfigApi,
  bankListApi,
  memberApi,
  telegramApi,
} from "@/lib/api";
import type {
  TenantResponse,
  TenantUpdate,
  AISettings,
  AIProvider,
  AISettingsUpdate,
  BankConfigResponse,
  BankOption,
  BankConfigCreate,
  MemberResponse,
  TelegramStatusResponse,
} from "@/lib/types";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { useAuth } from "@/lib/auth";
import { BankConfigCard } from "@/components/bank-configs/BankConfigCard";
import { BankConfigForm } from "@/components/bank-configs/BankConfigForm";
import { useLocale } from "@/lib/locale-context";
import QRCode from "qrcode";
import Image from "next/image";
import gsap from "gsap";

export default function SettingsPage() {
  const params = useParams();
  const router = useRouter();
  const { user } = useAuth();
  const { t } = useLocale();
  const tenantId = params.tenantId as string;
  const webhookEndpoint = `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/api/webhooks/sepay/${tenantId}`;

  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [name, setName] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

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

  // Bank Config state
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [bankConfigs, setBankConfigs] = useState<BankConfigResponse[]>([]);
  const [bankOptions, setBankOptions] = useState<BankOption[]>([]);
  const [showBankConfigForm, setShowBankConfigForm] = useState(false);
  const [editingConfig, setEditingConfig] = useState<
    BankConfigResponse | undefined
  >();
  const [previewConfig, setPreviewConfig] = useState<BankConfigResponse | null>(
    null,
  );
  const [previewQrUrl, setPreviewQrUrl] = useState<string | null>(null);

  const cardsRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const currentTenantMember = findCurrentTenantMember(members, user?.id);
  const canEditBankConfig =
    currentTenantMember &&
    (currentTenantMember.role === "owner" ||
      currentTenantMember.role === "admin");

  useEffect(() => {
    async function loadTenant() {
      try {
        setIsLoading(true);
        const data = await tenantApi.get(tenantId);
        setTenant(data);
        setName(data.name);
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
    async function loadBankData() {
      try {
        const [membersData, bConfigs, bOptions] = await Promise.all([
          memberApi.list(tenantId),
          bankConfigApi.list(tenantId),
          bankListApi.list(),
        ]);
        setMembers(membersData.items);
        setBankConfigs(bConfigs);
        setBankOptions(bOptions);
      } catch (error) {
        console.error("Failed to load bank config data:", error);
      }
    }

    loadBankData();
  }, [tenantId]);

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
    if (!containerRef.current) return;

    const ctx = gsap.context(() => {
      gsap.from(".animate-header", {
        y: -20,
        opacity: 0,
        duration: 0.6,
        ease: "power3.out",
      });
      gsap.from(cardsRef.current?.children || [], {
        opacity: 0,
        y: 20,
        stagger: 0.1,
        duration: 0.4,
        ease: "power2.out",
        delay: 0.2,
      });
    }, containerRef);
    return () => ctx.revert();
  }, [tenant, bankConfigs]);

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

  async function handleCopyWebhookEndpoint() {
    try {
      await navigator.clipboard.writeText(webhookEndpoint);
      toast.success(t("settings.toast.webhookCopied"));
    } catch (error) {
      console.error("Failed to copy webhook endpoint:", error);
      toast.error(t("settings.toast.webhookCopyFailed"));
    }
  }

  async function handleLeaveGroup() {
    if (!confirm(t("settings.confirm.leave"))) {
      return;
    }

    try {
      await tenantApi.leave(tenantId);
      toast.success(t("settings.toast.leftGroup"));
      router.push("/");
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
      router.push("/");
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
      await aiSettingsApi.delete();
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

  // Bank Config handlers
  const handleCreateBankConfig = async (data: BankConfigCreate) => {
    try {
      const newConfig = await bankConfigApi.create(tenantId, data);
      setBankConfigs((prev) => [...prev, newConfig]);
      setShowBankConfigForm(false);
      toast.success(t("settings.toast.bankAdded"));
    } catch (error) {
      console.error(error);
      toast.error(t("settings.toast.bankAddFailed"));
    }
  };

  const handleUpdateBankConfig = async (data: BankConfigCreate) => {
    if (!editingConfig) return;
    try {
      const updated = await bankConfigApi.update(
        tenantId,
        editingConfig.id,
        data,
      );
      setBankConfigs((prev) =>
        prev.map((c) => (c.id === updated.id ? updated : c)),
      );
      setEditingConfig(undefined);
      setShowBankConfigForm(false);
      toast.success(t("settings.toast.bankUpdated"));
    } catch (error) {
      console.error(error);
      toast.error(t("settings.toast.bankUpdateFailed"));
    }
  };

  const handleDeleteBankConfig = async (id: string) => {
    if (!confirm(t("settings.confirm.deleteBank"))) return;
    try {
      await bankConfigApi.delete(tenantId, id);
      setBankConfigs((prev) => prev.filter((c) => c.id !== id));
      toast.success(t("settings.toast.bankDeleted"));
    } catch (error) {
      console.error(error);
      toast.error(t("settings.toast.bankDeleteFailed"));
    }
  };

  const handleOpenAddForm = () => {
    setEditingConfig(undefined);
    setShowBankConfigForm(true);
  };

  const handleOpenEditForm = (config: BankConfigResponse) => {
    setEditingConfig(config);
    setShowBankConfigForm(true);
  };

  const handlePreviewQR = async (config: BankConfigResponse) => {
    setPreviewConfig(config);
    try {
      // Create a simple mock Bank QR payload for preview
      // Format: 00020101021138540010A00000072701200006970415010612345653037045405500005802VN62110007PREVIEW6304XXXX
      // For preview, we just show the account info and a fixed amount
      const qrPayload = `00020101021138540010A00000072701200006${config.bank_bin}0106${config.bank_account_number}53037045405500005802VN62110007PREVIEW6304`;
      const url = await QRCode.toDataURL(qrPayload, { width: 400, margin: 1 });
      setPreviewQrUrl(url);
    } catch (error) {
      console.error(error);
      toast.error(t("settings.toast.qrPreviewFailed"));
    }
  };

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

        <Card>
          <CardHeader>
            <CardTitle>{t("settings.webhook.title")}</CardTitle>
            <CardDescription>{t("settings.webhook.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="webhook-endpoint" className="text-sm font-medium">
                {t("settings.webhook.endpoint")}
              </label>
              <div className="flex gap-2">
                <Input
                  id="webhook-endpoint"
                  value={webhookEndpoint}
                  readOnly
                  className="font-mono text-xs"
                />
                <Button onClick={handleCopyWebhookEndpoint} variant="outline">
                  <Copy className="h-4 w-4" />
                </Button>
              </div>
            </div>

            <div className="space-y-2">
              <label htmlFor="webhook-secret" className="text-sm font-medium">
                {t("settings.webhook.secret")}
              </label>
              <Input
                id="webhook-secret"
                value={t("settings.webhook.secretValue")}
                readOnly
                disabled
                className="bg-muted"
              />
              <p className="text-xs text-muted-foreground">
                {t("settings.webhook.secretHelp")}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Landmark className="h-5 w-5" />
              {t("settings.bank.title")}
            </CardTitle>
            <CardDescription>{t("settings.bank.desc")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canEditBankConfig && (
              <Button onClick={handleOpenAddForm}>
                {t("settings.bank.add")}
              </Button>
            )}

            {bankConfigs.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                {t("settings.bank.none")}
              </p>
            ) : (
              <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                {bankConfigs.map((config) => (
                  <BankConfigCard
                    key={config.id}
                    config={config}
                    canEdit={canEditBankConfig ?? false}
                    onEdit={() => handleOpenEditForm(config)}
                    onDelete={() => handleDeleteBankConfig(config.id)}
                    onPreviewQR={() => handlePreviewQR(config)}
                  />
                ))}
              </div>
            )}
          </CardContent>
        </Card>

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

      {/* Bank Config Dialog */}
      <Dialog open={showBankConfigForm} onOpenChange={setShowBankConfigForm}>
        <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              {editingConfig
                ? t("settings.bank.dialogUpdate")
                : t("settings.bank.dialogAdd")}
            </DialogTitle>
          </DialogHeader>
          <BankConfigForm
            initialData={editingConfig}
            bankList={bankOptions}
            onSubmit={
              editingConfig ? handleUpdateBankConfig : handleCreateBankConfig
            }
            onCancel={() => setShowBankConfigForm(false)}
          />
        </DialogContent>
      </Dialog>
      {/* Preview QR Dialog */}
      <Dialog
        open={!!previewConfig}
        onOpenChange={(open) => !open && setPreviewConfig(null)}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{t("settings.bank.previewTitle")}</DialogTitle>
          </DialogHeader>
          <div className="flex flex-col items-center justify-center space-y-4 py-4">
            {previewQrUrl && (
              <div className="rounded-xl border bg-white p-4 shadow-sm">
                <Image
                  src={previewQrUrl}
                  alt="Bank QR Preview"
                  width={300}
                  height={300}
                  className="mx-auto h-auto w-full max-w-[280px]"
                />
              </div>
            )}
            <div className="text-center space-y-1">
              <p className="font-bold text-lg">
                {previewConfig?.bank_short_name}
              </p>
              <p className="font-mono text-sm">
                {previewConfig?.bank_account_number}
              </p>
              <p className="font-medium text-muted-foreground uppercase text-xs tracking-wider">
                {previewConfig?.bank_account_name}
              </p>
            </div>
            <div className="w-full rounded-lg bg-amber-500/10 p-3 border border-amber-500/20">
              <p className="text-[10px] text-amber-600 dark:text-amber-400 leading-tight">
                <strong>{t("settings.bank.previewNoteTitle")}</strong>{" "}
                {t("settings.bank.previewNoteBody")}
              </p>
            </div>
          </div>
          <div className="flex justify-center">
            <Button variant="outline" onClick={() => setPreviewConfig(null)}>
              {t("settings.common.close")}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
