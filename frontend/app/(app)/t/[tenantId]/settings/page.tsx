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
import QRCode from "qrcode";
import Image from "next/image";
import gsap from "gsap";

export default function SettingsPage() {
  const params = useParams();
  const router = useRouter();
  const { user } = useAuth();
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
        toast.error("Failed to load group settings");
      } finally {
        setIsLoading(false);
      }
    }

    loadTenant();
  }, [tenantId]);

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
      toast.error("Group name cannot be empty");
      return;
    }

    try {
      setIsSaving(true);
      const update: TenantUpdate = { name };
      const updated = await tenantApi.update(tenantId, update);
      setTenant(updated);
      toast.success("Group name updated successfully");
    } catch (error) {
      console.error("Failed to update tenant:", error);
      toast.error("Failed to update group name");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleCopyInviteCode() {
    if (!tenant?.invite_code) return;

    try {
      await navigator.clipboard.writeText(tenant.invite_code);
      toast.success("Invite code copied to clipboard");
    } catch (error) {
      console.error("Failed to copy invite code:", error);
      toast.error("Failed to copy invite code");
    }
  }

  async function handleCopyWebhookEndpoint() {
    try {
      await navigator.clipboard.writeText(webhookEndpoint);
      toast.success("Webhook endpoint copied to clipboard");
    } catch (error) {
      console.error("Failed to copy webhook endpoint:", error);
      toast.error("Failed to copy webhook endpoint");
    }
  }

  async function handleLeaveGroup() {
    if (
      !confirm(
        "Are you sure you want to leave this group? This action cannot be undone.",
      )
    ) {
      return;
    }

    try {
      await tenantApi.leave(tenantId);
      toast.success("You have left the group");
      router.push("/");
    } catch (error) {
      console.error("Failed to leave group:", error);
      toast.error("Failed to leave group");
    }
  }

  async function handleDeleteGroup() {
    if (
      !confirm(
        "Are you sure you want to delete this group? All data will be permanently lost. This action cannot be undone.",
      )
    ) {
      return;
    }

    if (
      !confirm(
        'This will delete ALL data including members, payments, and cash outs. Type "DELETE" to confirm.',
      )
    ) {
      return;
    }

    try {
      await tenantApi.delete(tenantId);
      toast.success("Group deleted successfully");
      router.push("/");
    } catch (error) {
      console.error("Failed to delete group:", error);
      toast.error("Failed to delete group");
    }
  }

  async function handleSaveAISettings() {
    if (!apiKey.trim()) {
      toast.error("Please enter an API key");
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
      toast.success("AI settings saved successfully");
    } catch (error) {
      console.error("Failed to save AI settings:", error);
      toast.error("Failed to save AI settings");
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
      toast.success("API key deleted");
    } catch (error) {
      console.error("Failed to delete API key:", error);
      toast.error("Failed to delete API key");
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
      toast.success("Bank account added successfully");
    } catch (error) {
      console.error(error);
      toast.error("Failed to add bank account");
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
      toast.success("Updated successfully");
    } catch (error) {
      console.error(error);
      toast.error("Failed to update bank account");
    }
  };

  const handleDeleteBankConfig = async (id: string) => {
    if (!confirm("Are you sure you want to delete?")) return;
    try {
      await bankConfigApi.delete(tenantId, id);
      setBankConfigs((prev) => prev.filter((c) => c.id !== id));
      toast.success("Deleted successfully");
    } catch (error) {
      console.error(error);
      toast.error("Failed to delete bank account");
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
      toast.error("Failed to create QR preview");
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
      toast.error("Không thể lấy mã liên kết Telegram");
    } finally {
      setIsLinkingTelegram(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-muted-foreground">Loading settings...</p>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-10 pb-12">
      {/* Premium Hero Card */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-white p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="flex items-center gap-6">
          <div className="h-16 w-16 shrink-0 rounded-2xl bg-primary/10 flex items-center justify-center text-primary shadow-inner">
            <Settings className="h-8 w-8" />
          </div>
          <div className="space-y-1">
            <h1 className="text-4xl font-heading font-black tracking-tight text-foreground">
              {"Group Settings"}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {"Manage your group\u0027s configuration"}
            </p>
          </div>
        </div>
      </div>

      <div ref={cardsRef} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Group Information</CardTitle>
            <CardDescription>Update your group details</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="name" className="text-sm font-medium">
                Group Name
              </label>
              <div className="flex gap-2">
                <Input
                  id="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Enter group name"
                />
                <Button onClick={handleUpdateName} disabled={isSaving}>
                  {isSaving ? "Saving..." : "Save"}
                </Button>
              </div>
            </div>

            <Separator />

            <div className="space-y-2">
              <label className="text-sm font-medium">Invite Code</label>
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
                Share this code with others to let them join your group
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Webhook Configuration</CardTitle>
            <CardDescription>
              Use this endpoint when configuring SePay webhooks
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="webhook-endpoint" className="text-sm font-medium">
                SePay Webhook Endpoint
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
                Webhook Secret
              </label>
              <Input
                id="webhook-secret"
                value="Managed on the backend"
                readOnly
                disabled
                className="bg-muted"
              />
              <p className="text-xs text-muted-foreground">
                The current API does not expose webhook secret management yet.
                Use the endpoint above with your configured backend secret.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Landmark className="h-5 w-5" />
              Bank Account Configuration
            </CardTitle>
            <CardDescription>
              Manage bank accounts used to receive transfers from members
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {canEditBankConfig && (
              <Button onClick={handleOpenAddForm}>Add account</Button>
            )}

            {bankConfigs.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No bank accounts configured yet.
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
              AI Settings
            </CardTitle>
            <CardDescription>
              Configure AI provider and API key for virtual assistant
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="provider">AI Provider</Label>
              <Select
                value={selectedProvider}
                onValueChange={(value: AIProvider) =>
                  setSelectedProvider(value)
                }
              >
                <SelectTrigger id="provider">
                  <SelectValue placeholder="Select provider" />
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
              <Label htmlFor="apiKey">API Key</Label>
              <Input
                id="apiKey"
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={
                  aiSettings?.has_custom_key
                    ? "••••••••••••••••"
                    : "Enter your API key"
                }
              />
              <p className="text-xs text-muted-foreground">
                {aiSettings?.has_custom_key
                  ? "Using custom API key. Enter a new key to change."
                  : "Using system API key. Enter a key to use your own key."}
              </p>
            </div>

            <div className="flex gap-2">
              <Button
                onClick={handleSaveAISettings}
                disabled={isSavingAi || !apiKey.trim()}
              >
                {isSavingAi ? "Saving..." : "Save"}
              </Button>
              {aiSettings?.has_custom_key && (
                <Button
                  onClick={handleDeleteApiKey}
                  variant="outline"
                  disabled={isSavingAi}
                >
                  Delete API Key
                </Button>
              )}
            </div>

            <Separator />

            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs text-muted-foreground">
                <strong className="text-foreground">Note:</strong> Your API key
                is stored securely and used only for your AI requests. Deleting
                the API key will revert to using the system key.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Send className="h-5 w-5" />
              Telegram Integration
            </CardTitle>
            <CardDescription>
              Link your Telegram account to chat with the badminton assistant
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium">Status</p>
                {telegramStatus?.is_linked ? (
                  <p className="text-sm text-green-600 font-medium">
                    Linked ✅
                  </p>
                ) : (
                  <p className="text-sm text-muted-foreground">Not linked ❌</p>
                )}
              </div>
              <Button
                onClick={handleConnectTelegram}
                disabled={isLinkingTelegram}
                variant={telegramStatus?.is_linked ? "outline" : "default"}
              >
                {telegramStatus?.is_linked ? "Re-connect" : "Connect Telegram"}
              </Button>
            </div>

            {telegramStatus?.is_linked && (
              <div className="text-xs text-muted-foreground bg-muted p-2 rounded">
                <p>Telegram User ID: {telegramStatus.telegram_user_id}</p>
              </div>
            )}

            <div className="rounded-lg bg-blue-50 p-3 border border-blue-100">
              <p className="text-xs text-blue-800 leading-tight">
                <strong>How it works:</strong> Clicking Connect will open
                Telegram. Send the <code>/start</code> command to automatically
                link your account. Once linked, the assistant will recognize you
                in both private and group chats.
              </p>
            </div>
          </CardContent>
        </Card>

        <Card className="border-destructive/50">
          <CardHeader>
            <CardTitle className="text-destructive">Danger Zone</CardTitle>
            <CardDescription>
              Irreversible and destructive actions
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium">Leave Group</p>
                <p className="text-sm text-muted-foreground">
                  Remove yourself from this group
                </p>
              </div>
              <Button onClick={handleLeaveGroup} variant="outline">
                <LogOut className="mr-2 h-4 w-4" />
                Leave
              </Button>
            </div>

            <Separator />

            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-destructive">Delete Group</p>
                <p className="text-sm text-muted-foreground">
                  Permanently delete this group and all its data
                </p>
              </div>
              <Button onClick={handleDeleteGroup} variant="destructive">
                <Trash2 className="mr-2 h-4 w-4" />
                Delete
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
              {editingConfig ? "Update bank account" : "Add bank account"}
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
            <DialogTitle>Preview Bank QR</DialogTitle>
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
            <div className="w-full rounded-lg bg-orange-50 p-3 border border-orange-100">
              <p className="text-[10px] text-orange-800 leading-tight">
                <strong>Note:</strong> This is a preview of the Bank QR.
                Transfer content and amount will be automatically generated when
                a member performs a specific transaction.
              </p>
            </div>
          </div>
          <div className="flex justify-center">
            <Button variant="outline" onClick={() => setPreviewConfig(null)}>
              Close
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
