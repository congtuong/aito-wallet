import { agentsRequest, ApiError, getAgentsBaseUrl } from "@/lib/api/http";
import type { LLMConfig, LLMProvider } from "@/components/settings/types/llm-settings";

/** Raised when `/api/llm/*` never reached the agents service — typically the
 *  request fell through to the backend because nginx didn't route it. */
export class AgentsServiceUnavailableError extends Error {
  constructor() {
    const origin = getAgentsBaseUrl() || "this origin";
    super(
      `AI settings service is unreachable at ${origin}. Route /api/llm to the agents service or set NEXT_PUBLIC_AGENTS_URL.`,
    );
    this.name = "AgentsServiceUnavailableError";
  }
}

async function llmRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  try {
    return await agentsRequest<T>(path, options);
  } catch (error) {
    // 404/405 means a proxy answered instead of the agents service; 502–504
    // means the proxy could not reach it; a SyntaxError means the body was an
    // HTML error page. A TypeError is only a network failure when the runtime
    // says so — an unrelated TypeError must keep its own message.
    if (
      (error instanceof ApiError &&
        [404, 405, 502, 503, 504].includes(error.status)) ||
      error instanceof SyntaxError ||
      (error instanceof TypeError &&
        /fetch|network|load failed/i.test(error.message))
    ) {
      throw new AgentsServiceUnavailableError();
    }
    throw error;
  }
}

export const llmSettingsApi = {
  providers(): Promise<LLMProvider[]> {
    return llmRequest<LLMProvider[]>("/api/llm/providers");
  },

  models(provider: string, query = ""): Promise<string[]> {
    const search = query ? `?q=${encodeURIComponent(query)}` : "";
    return llmRequest<{ models: string[] }>(
      `/api/llm/providers/${encodeURIComponent(provider)}/models${search}`,
    ).then((data) => data.models);
  },

  get(): Promise<LLMConfig> {
    return llmRequest<LLMConfig>("/api/llm/config");
  },

  save(provider: string, fields: Record<string, string>): Promise<LLMConfig> {
    return llmRequest<LLMConfig>("/api/llm/config", {
      method: "PUT",
      body: JSON.stringify({ provider, fields }),
    });
  },

  delete(): Promise<void> {
    return llmRequest("/api/llm/config", { method: "DELETE" });
  },
};
