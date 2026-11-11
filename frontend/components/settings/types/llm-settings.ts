export type LLMFieldKind = "text" | "password" | "url" | "json" | "select";

export interface LLMProviderField {
  name: string;
  label: string;
  kind: LLMFieldKind;
  required: boolean;
  secret: boolean;
  placeholder: string | null;
  default: string | null;
  options: string[];
  help: string | null;
}

export interface LLMProvider {
  id: string;
  label: string;
  auth_mode: string;
  model_prefix: string | null;
  default_model: string | null;
  docs_url: string | null;
  experimental: boolean;
  fields: LLMProviderField[];
}

export interface LLMConfig {
  configured: boolean;
  provider: string | null;
  provider_label?: string;
  model: string | null;
  fields: Record<string, string>;
}
