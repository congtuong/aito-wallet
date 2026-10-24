"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Button } from "@/components/members/ui/button";

interface AccountInfoFormProps {
  initialName: string;
  initialEmail: string;
  initialPhone: string;
  t: (key: string) => string;
}

export function AccountInfoForm({
  initialName,
  initialEmail,
  initialPhone,
  t,
}: AccountInfoFormProps) {
  const [name, setName] = useState(initialName);
  const [email, setEmail] = useState(initialEmail);
  const [phone, setPhone] = useState(initialPhone);
  const [isSaving, setIsSaving] = useState(false);

  async function handleUpdateProfile() {
    if (!name.trim()) {
      toast.error(t("profile.accountInfo.toast.nameEmpty"));
      return;
    }

    if (!email.trim()) {
      toast.error(t("profile.accountInfo.toast.emailEmpty"));
      return;
    }

    try {
      setIsSaving(true);
      // Simulate API call
      await new Promise((resolve) => setTimeout(resolve, 500));
      toast.success(t("profile.accountInfo.toast.updated"));
    } catch (error) {
      console.error("Failed to update profile:", error);
      toast.error(t("profile.accountInfo.toast.updateFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="name">{t("profile.accountInfo.name")}</Label>
        <Input
          id="name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder={t("profile.accountInfo.namePlaceholder")}
          className="bg-background"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="email">{t("profile.accountInfo.email")}</Label>
        <Input
          id="email"
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder={t("profile.accountInfo.emailPlaceholder")}
          className="bg-background"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="phone">{t("profile.accountInfo.phone")}</Label>
        <Input
          id="phone"
          type="tel"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder={t("profile.accountInfo.phonePlaceholder")}
          className="bg-background"
        />
      </div>

      <div className="pt-4">
        <Button onClick={handleUpdateProfile} disabled={isSaving}>
          {isSaving
            ? t("profile.accountInfo.saving")
            : t("profile.accountInfo.save")}
        </Button>
      </div>
    </div>
  );
}
