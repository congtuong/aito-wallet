"use client";

import { useEffect, useMemo, useState, type ChangeEvent } from "react";
import { ExternalLink, Loader2, Trash2 } from "lucide-react";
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
import { llmSettingsApi } from "@/components/settings/api/llm-settings";
import { ApiError } from "@/lib/api/http";
import { useLocale } from "@/components/members/context/locale-context";
import type {
  LLMConfig,
  LLMProvider,
  LLMProviderField,
} from "@/components/settings/types/llm-settings";

const MASKED = "••••••••";

interface AiSettingsFormProps {
  onConfigChange: (settings: LLMConfig | null, activeProvider: string) => void;
}

function defaultFields(provider: LLMProvider): Record<string, string> {
  return Object.fromEntries(
    provider.fields.map((field) => [
      field.name,
      field.default ?? (field.kind === "select" ? field.options[0] ?? "" : ""),
    ]),
  );
}

function fieldsForProvider(
  provider: LLMProvider,
  config: LLMConfig | null,
): Record<string, string> {
  if (config?.configured && config.provider === provider.id) {
    return { ...defaultFields(provider), ...config.fields };
  }
  return defaultFields(provider);
}

export function AiSettingsForm({ onConfigChange }: AiSettingsFormProps) {
  const { t } = useLocale();
  const [providers, setProviders] = useState<LLMProvider[]>([]);
  const [config, setConfig] = useState<LLMConfig | null>(null);
  const [providerId, setProviderId] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [models, setModels] = useState<string[]>([]);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  const provider = useMemo(
    () => providers.find((item) => item.id === providerId) ?? null,
    [providers, providerId],
  );

  useEffect(() => {
    let cancelled = false;
    Promise.all([llmSettingsApi.providers(), llmSettingsApi.get()])
      .then(([catalog, current]) => {
        if (cancelled) return;
        setProviders(catalog);
        setConfig(current);
        const initial =
          catalog.find((item) => item.id === current.provider) ??
          catalog.find((item) => item.id === "openai") ??
          catalog[0];
        setProviderId(initial?.id ?? "");
        setFields(initial ? fieldsForProvider(initial, current) : {});
        onConfigChange(current.configured ? current : null, initial?.id ?? "");
      })
      .catch((error) => {
        console.error("Failed to load LLM settings:", error);
        toast.error(
          error instanceof Error && error.message
            ? error.message
            : t("settings.toast.aiLoadFailed"),
        );
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!providerId) return;
    let cancelled = false;
    llmSettingsApi
      .models(providerId)
      .then((rows) => {
        if (!cancelled) setModels(rows);
      })
      .catch(() => {
        if (!cancelled) setModels([]);
      });
    return () => {
      cancelled = true;
    };
  }, [providerId]);

  const handleProviderChange = (nextId: string) => {
    const next = providers.find((item) => item.id === nextId);
    setProviderId(nextId);
    setFields(next ? fieldsForProvider(next, config) : {});
    setFieldErrors({});
    onConfigChange(config?.configured ? config : null, nextId);
  };

  const setField = (name: string, value: string) => {
    setFields((current) => ({ ...current, [name]: value }));
    setFieldErrors((current) => {
      if (!current[name]) return current;
      const next = { ...current };
      delete next[name];
      return next;
    });
  };

  const isConfigured = Boolean(
    config?.configured && config.provider === providerId,
  );

  async function handleSave() {
    if (!provider) return;
    const payload: Record<string, string> = {};
    for (const field of provider.fields) {
      const value = (fields[field.name] ?? "").trim();
      if (value === MASKED && isConfigured) continue;
      if (value) payload[field.name] = value;
    }

    try {
      setIsSaving(true);
      setFieldErrors({});
      const updated = await llmSettingsApi.save(provider.id, payload);
      setConfig(updated);
      setFields(fieldsForProvider(provider, updated));
      onConfigChange(updated, updated.provider ?? provider.id);
      toast.success(t("settings.toast.aiSaved"));
    } catch (error) {
      console.error("Failed to save LLM settings:", error);
      if (error instanceof ApiError && error.fields) {
        setFieldErrors(error.fields);
      }
      toast.error(
        error instanceof Error && error.message
          ? error.message
          : t("settings.toast.aiSaveFailed"),
      );
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDelete() {
    try {
      setIsSaving(true);
      await llmSettingsApi.delete();
      setConfig(null);
      setFields(provider ? defaultFields(provider) : {});
      onConfigChange(null, providerId);
      toast.success(t("settings.toast.aiDeleted"));
    } catch (error) {
      console.error("Failed to delete LLM settings:", error);
      toast.error(
        error instanceof Error && error.message
          ? error.message
          : t("settings.toast.aiDeleteFailed"),
      );
    } finally {
      setIsSaving(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="llmProvider">{t("settings.ai.provider")}</Label>
        <Select value={providerId} onValueChange={handleProviderChange}>
          <SelectTrigger id="llmProvider">
            <SelectValue placeholder={t("settings.ai.providerPlaceholder")} />
          </SelectTrigger>
          <SelectContent>
            {providers.map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.label}
                {item.experimental ? " (experimental)" : ""}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {provider?.docs_url ? (
          <a
            href={provider.docs_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
          >
            {t("settings.ai.providerDocs")}
            <ExternalLink className="h-3 w-3" />
          </a>
        ) : null}
      </div>

      {provider?.fields.map((field) => (
        <ProviderFieldInput
          key={field.name}
          field={field}
          value={fields[field.name] ?? ""}
          models={field.name === "model" ? models : []}
          error={fieldErrors[field.name]}
          onChange={(value) => setField(field.name, value)}
        />
      ))}

      <div className="flex flex-wrap gap-2">
        <Button onClick={handleSave} disabled={isSaving} data-testid="llm-save">
          {isSaving ? t("settings.common.saving") : t("settings.common.save")}
        </Button>
        {isConfigured ? (
          <Button
            onClick={handleDelete}
            variant="outline"
            disabled={isSaving}
            data-testid="llm-delete"
          >
            <Trash2 className="mr-1.5 h-4 w-4" />
            {t("settings.ai.deleteKey")}
          </Button>
        ) : null}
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

function ProviderFieldInput({
  field,
  value,
  models,
  error,
  onChange,
}: {
  field: LLMProviderField;
  value: string;
  models: string[];
  error?: string;
  onChange: (value: string) => void;
}) {
  const { t } = useLocale();
  const inputId = `llm-${field.name}`;
  const placeholder =
    field.secret && value === MASKED
      ? t("settings.ai.apiKeyMasked")
      : field.placeholder ?? field.default ?? "";

  if (field.kind === "select") {
    return (
      <div className="space-y-1.5">
        <Label htmlFor={inputId}>{field.label}</Label>
        <Select value={value} onValueChange={onChange}>
          <SelectTrigger id={inputId}>
            <SelectValue placeholder={field.label} />
          </SelectTrigger>
          <SelectContent>
            {field.options.map((option) => (
              <SelectItem key={option} value={option}>
                {option}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {error ? (
          <p className="text-xs text-destructive">{error}</p>
        ) : field.help ? (
          <p className="text-xs text-muted-foreground">{field.help}</p>
        ) : null}
      </div>
    );
  }

  const common = {
    id: inputId,
    value,
    "aria-invalid": Boolean(error),
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      onChange(event.target.value),
    placeholder,
    required: field.required && !(field.secret && value === MASKED),
    "data-testid": `llm-field-${field.name}`,
  };

  return (
    <div className="space-y-1.5">
      <Label htmlFor={inputId}>
        {field.label}
        {field.required ? " *" : ""}
      </Label>
      {field.kind === "json" ? (
        <textarea
          {...common}
          rows={5}
          className="w-full rounded-md border bg-muted/40 px-3 py-2 font-mono text-xs outline-none focus:bg-background focus-visible:ring-2 focus-visible:ring-ring"
        />
      ) : (
        <Input
          {...common}
          type={field.secret ? "password" : field.kind === "url" ? "url" : "text"}
          list={field.name === "model" && models.length ? "llm-model-options" : undefined}
          className="h-10 bg-muted/40 font-mono text-sm"
        />
      )}
      {field.name === "model" && models.length ? (
        <datalist id="llm-model-options">
          {models.map((model) => (
            <option key={model} value={model} />
          ))}
        </datalist>
      ) : null}
      {error ? (
        <p className="text-xs text-destructive">{error}</p>
      ) : field.help ? (
        <p className="text-xs text-muted-foreground">{field.help}</p>
      ) : null}
    </div>
  );
}
