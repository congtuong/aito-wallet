import { beforeEach, describe, expect, jest, test } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { toast } from "sonner";

const mockProviders = jest.fn();
const mockModels = jest.fn();
const mockGet = jest.fn();
const mockSave = jest.fn();
const mockDelete = jest.fn();

jest.mock("@/components/settings/api/llm-settings", () => ({
  llmSettingsApi: {
    providers: mockProviders,
    models: mockModels,
    get: mockGet,
    save: mockSave,
    delete: mockDelete,
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

jest.mock("sonner", () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

import { AiSettingsForm } from "../group/AiSettingsForm";

const openai = {
  id: "openai",
  label: "OpenAI",
  auth_mode: "api_key",
  model_prefix: "openai",
  default_model: "gpt-4o",
  docs_url: null,
  experimental: false,
  fields: [
    { name: "model", label: "Model", kind: "text", required: true, secret: false, placeholder: null, default: "gpt-4o", options: [], help: null },
    { name: "api_key", label: "API key", kind: "password", required: true, secret: true, placeholder: null, default: null, options: [], help: null },
  ],
};

const azure = {
  ...openai,
  id: "azure",
  label: "Azure OpenAI",
  fields: [
    ...openai.fields,
    { name: "api_base", label: "Endpoint", kind: "url", required: true, secret: false, placeholder: null, default: null, options: [], help: null },
  ],
};

describe("AiSettingsForm", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockProviders.mockResolvedValue([openai, azure]);
    mockModels.mockResolvedValue(["gpt-4o", "gpt-4o-mini"]);
    mockGet.mockResolvedValue({ configured: false, provider: null, model: null, fields: {} });
  });

  test("renders catalog fields and saves the provider payload", async () => {
    mockSave.mockResolvedValue({
      configured: true,
      provider: "openai",
      provider_label: "OpenAI",
      model: "gpt-4o",
      fields: { model: "gpt-4o", api_key: "••••••••" },
    });

    render(<AiSettingsForm onConfigChange={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("llm-field-model")).toBeTruthy());

    fireEvent.change(screen.getByTestId("llm-field-model"), { target: { value: "gpt-4o" } });
    fireEvent.change(screen.getByTestId("llm-field-api_key"), { target: { value: "sk-test" } });
    fireEvent.click(screen.getByTestId("llm-save"));

    await waitFor(() =>
      expect(mockSave).toHaveBeenCalledWith("openai", {
        model: "gpt-4o",
        api_key: "sk-test",
      }),
    );
  });

  test("surfaces the agents-routing error instead of a generic failure", async () => {
    mockProviders.mockRejectedValue(
      new Error(
        "AI settings service is unreachable at this origin. Route /api/llm to the agents service.",
      ),
    );

    render(<AiSettingsForm onConfigChange={() => {}} />);

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        "AI settings service is unreachable at this origin. Route /api/llm to the agents service.",
      ),
    );
  });

  test("does not resend a masked saved secret", async () => {
    mockGet.mockResolvedValue({
      configured: true,
      provider: "openai",
      provider_label: "OpenAI",
      model: "gpt-4o",
      fields: { model: "gpt-4o", api_key: "••••••••" },
    });
    mockSave.mockResolvedValue({
      configured: true,
      provider: "openai",
      provider_label: "OpenAI",
      model: "gpt-4o",
      fields: { model: "gpt-4o", api_key: "••••••••" },
    });

    render(<AiSettingsForm onConfigChange={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("llm-save")).toBeTruthy());
    fireEvent.click(screen.getByTestId("llm-save"));

    await waitFor(() => expect(mockSave).toHaveBeenCalledWith("openai", { model: "gpt-4o" }));
  });

});
