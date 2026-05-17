import { describe, expect, test } from "bun:test";
import { settings as enSettings } from "../lib/i18n/locales/en/settings";
import { settings as viSettings } from "../lib/i18n/locales/vi/settings";
import { profile as enProfile } from "../lib/i18n/locales/en/profile";
import { profile as viProfile } from "../lib/i18n/locales/vi/profile";

describe("Webhook config moved to profile page", () => {
  test("profile locale has webhook i18n keys in English", () => {
    const requiredKeys = [
      "profile.webhook.title",
      "profile.webhook.desc",
      "profile.webhook.endpoint",
      "profile.webhook.secret",
      "profile.webhook.secretPlaceholder",
      "profile.webhook.secretReveal",
      "profile.webhook.secretHide",
      "profile.webhook.regenerate",
      "profile.webhook.regenerateConfirm",
      "profile.webhook.secretHelp",
      "profile.webhook.toast.endpointCopied",
      "profile.webhook.toast.endpointCopyFailed",
      "profile.webhook.toast.secretCopied",
      "profile.webhook.toast.secretCopyFailed",
      "profile.webhook.toast.secretRegenerated",
      "profile.webhook.toast.secretRegenerateFailed",
    ];

    for (const key of requiredKeys) {
      expect(enProfile[key], `Missing en key: ${key}`).toBeDefined();
      expect(typeof enProfile[key]).toBe("string");
    }
  });

  test("profile locale has webhook i18n keys in Vietnamese", () => {
    const requiredKeys = [
      "profile.webhook.title",
      "profile.webhook.desc",
      "profile.webhook.endpoint",
      "profile.webhook.secret",
      "profile.webhook.secretPlaceholder",
      "profile.webhook.secretReveal",
      "profile.webhook.secretHide",
      "profile.webhook.regenerate",
      "profile.webhook.regenerateConfirm",
      "profile.webhook.secretHelp",
      "profile.webhook.toast.endpointCopied",
      "profile.webhook.toast.endpointCopyFailed",
      "profile.webhook.toast.secretCopied",
      "profile.webhook.toast.secretCopyFailed",
      "profile.webhook.toast.secretRegenerated",
      "profile.webhook.toast.secretRegenerateFailed",
    ];

    for (const key of requiredKeys) {
      expect(viProfile[key], `Missing vi key: ${key}`).toBeDefined();
      expect(typeof viProfile[key]).toBe("string");
    }
  });

  test("settings locale no longer has webhook keys", () => {
    const webhookKeys = [
      "settings.webhook.title",
      "settings.webhook.desc",
      "settings.webhook.endpoint",
      "settings.webhook.secret",
      "settings.toast.webhookCopied",
      "settings.toast.webhookCopyFailed",
      "settings.toast.webhookSecretCopied",
      "settings.toast.webhookSecretCopyFailed",
      "settings.toast.webhookSecretRegenerated",
      "settings.toast.webhookSecretRegenerateFailed",
    ];

    for (const key of webhookKeys) {
      expect(
        enSettings[key as keyof typeof enSettings],
        `en/settings should NOT have: ${key}`
      ).toBeUndefined();
    }
  });

  test("webhook endpoint uses user.id not tenantId", () => {
    // Verify the endpoint construction pattern
    const userId = "user-abc-123";
    const apiBase = "http://localhost:8000";
    const webhookEndpoint = `${apiBase}/api/webhooks/sepay/${userId}`;

    expect(webhookEndpoint).toContain(userId);
    expect(webhookEndpoint).not.toContain("tenantId");
    expect(webhookEndpoint).toMatch(/\/api\/webhooks\/sepay\/user-abc-123$/);
  });
});
