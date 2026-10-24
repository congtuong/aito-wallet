"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";
import { Separator } from "@/components/settings/ui/separator";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { aiSettingsApi } from "@/components/settings/api/ai-settings";
import { useLocale } from "@/components/members/context/locale-context";
import type { AISettings, AIProvider } from "@/components/settings/types/ai-settings";

interface AiSettingsFormProps {
  onConfigChange: (settings: AISettings | null, activeProvider: AIProvider) => void;
}

export function AiSettingsForm({ onConfigChange }: AiSettingsFormProps) {
  const { t } = useLocale();
  const [aiSettings, setAiSettings] = useState<AISettings | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<AIProvider>("gemini");
  const [apiKey, setApiKey] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    async function loadAISettings() {
      try {
        const data = await aiSettingsApi.get();
        setAiSettings(data);
        setSelectedProvider(data.provider);
        setApiKey("");
        onConfigChange(data, data.provider);
      } catch (error) {
        console.error("Failed to load AI settings:", error);
      }
    }

    loadAISettings();
  }, []);

  const handleProviderChange = (provider: AIProvider) => {
    setSelectedProvider(provider);
    onConfigChange(aiSettings, provider);
  };

  async function handleSaveAISettings() {
    if (!apiKey.trim()) {
      toast.error(t("settings.toast.aiKeyRequired"));
      return;
    }

    try {
      setIsSaving(true);
      const updated = await aiSettingsApi.update({
        provider: selectedProvider,
        api_key: apiKey,
      });
      setAiSettings(updated);
      setApiKey("");
      onConfigChange(updated, selectedProvider);
      toast.success(t("settings.toast.aiSaved"));
    } catch (error) {
      console.error("Failed to save AI settings:", error);
      toast.error(t("settings.toast.aiSaveFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDeleteApiKey() {
    try {
      setIsSaving(true);
      await aiSettingsApi.delete(selectedProvider);
      setAiSettings(null);
      setApiKey("");
      onConfigChange(null, selectedProvider);
      toast.success(t("settings.toast.aiDeleted"));
    } catch (error) {
      console.error("Failed to delete API key:", error);
      toast.error(t("settings.toast.aiDeleteFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="provider">{t("settings.ai.provider")}</Label>
        <Select value={selectedProvider} onValueChange={handleProviderChange}>
          <SelectTrigger id="provider">
            <SelectValue placeholder={t("settings.ai.providerPlaceholder")} />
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
        <Button onClick={handleSaveAISettings} disabled={isSaving || !apiKey.trim()}>
          {isSaving ? t("settings.common.saving") : t("settings.common.save")}
        </Button>
        {aiSettings?.has_custom_key && (
          <Button onClick={handleDeleteApiKey} variant="outline" disabled={isSaving}>
            {t("settings.ai.deleteKey")}
          </Button>
        )}
      </div>

      <Separator />

      <div className="rounded-lg bg-muted p-3">
        <p className="text-xs text-muted-foreground">
          <strong className="text-foreground">{t("settings.ai.noteTitle")}</strong>{" "}
          {t("settings.ai.noteBody")}
        </p>
      </div>
    </div>
  );
}
