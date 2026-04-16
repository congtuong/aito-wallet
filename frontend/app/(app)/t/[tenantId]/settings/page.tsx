"use client";

import { useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { Copy, Trash2, LogOut, Key } from "lucide-react";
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
import { tenantApi, aiSettingsApi } from "@/lib/api";
import type {
  TenantResponse,
  TenantUpdate,
  AISettings,
  AIProvider,
  AISettingsUpdate,
} from "@/lib/types";
import gsap from "gsap";

export default function SettingsPage() {
  const params = useParams();
  const router = useRouter();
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

  const cardsRef = useRef<HTMLDivElement>(null);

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
    if (!cardsRef.current) return;

    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });

    tl.from(cardsRef.current?.children || [], {
      opacity: 0,
      y: 20,
      stagger: 0.1,
      duration: 0.4,
    });
  }, [tenant]);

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
      toast.error("Vui lòng nhập API key");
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
      toast.success("Đã lưu cài đặt AI thành công");
    } catch (error) {
      console.error("Failed to save AI settings:", error);
      toast.error("Không thể lưu cài đặt AI");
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
      toast.success("Đã xóa API key");
    } catch (error) {
      console.error("Failed to delete API key:", error);
      toast.error("Không thể xóa API key");
    } finally {
      setIsSavingAi(false);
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
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Group Settings</h1>
        <p className="text-muted-foreground mt-1">
          Manage your group configuration
        </p>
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
              <Key className="h-5 w-5" />
              Cài đặt AI
            </CardTitle>
            <CardDescription>
              Thiết lập nhà cung cấp AI và API key cho trợ lý ảo
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="provider">Nhà cung cấp AI</Label>
              <Select
                value={selectedProvider}
                onValueChange={(value: AIProvider) =>
                  setSelectedProvider(value)
                }
              >
                <SelectTrigger id="provider">
                  <SelectValue placeholder="Chọn nhà cung cấp" />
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
                    : "Nhập API key của bạn"
                }
              />
              <p className="text-xs text-muted-foreground">
                {aiSettings?.has_custom_key
                  ? "Đang sử dụng API key tùy chỉnh. Nhập key mới để thay đổi."
                  : "Đang sử dụng API key của hệ thống. Nhập key để sử dụng key riêng của bạn."}
              </p>
            </div>

            <div className="flex gap-2">
              <Button
                onClick={handleSaveAISettings}
                disabled={isSavingAi || !apiKey.trim()}
              >
                {isSavingAi ? "Đang lưu..." : "Lưu"}
              </Button>
              {aiSettings?.has_custom_key && (
                <Button
                  onClick={handleDeleteApiKey}
                  variant="outline"
                  disabled={isSavingAi}
                >
                  Xóa API Key
                </Button>
              )}
            </div>

            <Separator />

            <div className="rounded-lg bg-muted p-3">
              <p className="text-xs text-muted-foreground">
                <strong className="text-foreground">Lưu ý:</strong> API key của
                bạn được lưu trữ an toàn và chỉ được sử dụng cho các yêu cầu AI
                của bạn. Xóa API key sẽ quay về sử dụng key của hệ thống.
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
    </div>
  );
}
