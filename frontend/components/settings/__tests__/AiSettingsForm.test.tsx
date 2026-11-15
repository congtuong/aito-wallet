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
import { ApiError } from "@/lib/api/http";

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

  test("shows the field error returned by a 422 save", async () => {
    mockSave.mockRejectedValue(
      new ApiError(422, "Some provider fields are invalid.", "invalid_llm_fields", {
        api_key: "This field is required.",
      }),
    );

    render(<AiSettingsForm onConfigChange={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("llm-save")).toBeTruthy());
    fireEvent.click(screen.getByTestId("llm-save"));

    await waitFor(() =>
      expect(screen.getByText("This field is required.")).toBeTruthy(),
    );
    expect(screen.getByTestId("llm-field-api_key").getAttribute("aria-invalid")).toBe("true");
  });

});

const vertex = {
  id: "vertex_ai",
  label: "Google Vertex AI",
  auth_mode: "gcp_service_account",
  model_prefix: "vertex_ai",
  default_model: "gemini-2.0-flash",
  docs_url: null,
  experimental: false,
  fields: [
    { name: "model", label: "Model", kind: "text", required: true, secret: false, placeholder: "gemini-2.0-flash", default: "gemini-2.0-flash", options: [], help: null },
    { name: "vertex_project", label: "Vertex Project", kind: "text", required: true, secret: false, placeholder: null, default: null, options: [], help: null },
    { name: "vertex_location", label: "Vertex Location", kind: "text", required: true, secret: false, placeholder: null, default: "us-central1", options: [], help: null },
    { name: "api_base", label: "API Base", kind: "url", required: false, secret: false, placeholder: null, default: null, options: [], help: null },
    { name: "vertex_credentials", label: "Vertex Credentials", kind: "json", required: false, secret: true, placeholder: null, default: null, options: [], help: null },
  ],
};

describe("AiSettingsForm generated catalog", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockProviders.mockResolvedValue([vertex]);
    mockModels.mockResolvedValue([]);
    mockGet.mockResolvedValue({ configured: false, provider: null, model: null, fields: {} });
  });

  test("renders a JSON credential field as a textarea and saves it", async () => {
    mockSave.mockResolvedValue({
      configured: true,
      provider: "vertex_ai",
      provider_label: "Google Vertex AI",
      model: "gemini-2.0-flash",
      fields: {},
    });

    render(<AiSettingsForm onConfigChange={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("llm-field-vertex_credentials")).toBeTruthy());

    expect(screen.getByTestId("llm-field-vertex_credentials").tagName).toBe("TEXTAREA");

    fireEvent.change(screen.getByTestId("llm-field-vertex_project"), { target: { value: "proj" } });
    fireEvent.change(screen.getByTestId("llm-field-vertex_credentials"), {
      target: { value: '{"type":"service_account"}' },
    });
    fireEvent.click(screen.getByTestId("llm-save"));

    await waitFor(() =>
      expect(mockSave).toHaveBeenCalledWith("vertex_ai", {
        model: "gemini-2.0-flash",
        vertex_project: "proj",
        vertex_location: "us-central1",
        vertex_credentials: '{"type":"service_account"}',
      }),
    );
  });

  test("shows a credential-rule error on every field the backend names", async () => {
    const message = "Provide one of: project_id or space_id.";
    mockSave.mockRejectedValue(
      new ApiError(422, "Some provider fields are invalid.", "invalid_llm_fields", {
        vertex_project: message,
        vertex_location: message,
      }),
    );

    render(<AiSettingsForm onConfigChange={() => {}} />);
    await waitFor(() => expect(screen.getByTestId("llm-save")).toBeTruthy());
    fireEvent.click(screen.getByTestId("llm-save"));

    await waitFor(() => expect(screen.getAllByText(message)).toHaveLength(2));
  });
});
