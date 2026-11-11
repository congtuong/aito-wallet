import { agentsRequest } from "@/lib/api/http";
import type { LLMConfig, LLMProvider } from "@/components/settings/types/llm-settings";

export const llmSettingsApi = {
  providers(): Promise<LLMProvider[]> {
    return agentsRequest<LLMProvider[]>("/api/llm/providers");
  },

  models(provider: string, query = ""): Promise<string[]> {
    const search = query ? `?q=${encodeURIComponent(query)}` : "";
    return agentsRequest<{ models: string[] }>(
      `/api/llm/providers/${encodeURIComponent(provider)}/models${search}`,
    ).then((data) => data.models);
  },

  get(): Promise<LLMConfig> {
    return agentsRequest<LLMConfig>("/api/llm/config");
  },

  save(provider: string, fields: Record<string, string>): Promise<LLMConfig> {
    return agentsRequest<LLMConfig>("/api/llm/config", {
      method: "PUT",
      body: JSON.stringify({ provider, fields }),
    });
  },

  delete(): Promise<void> {
    return agentsRequest("/api/llm/config", { method: "DELETE" });
  },
};
