"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Loader2, Plus } from "lucide-react";

import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { tenantApi, ApiError } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";

// "Create your first group" form. Reached:
//   - post-login when the user has no tenants
//   - post-register with no share context (direct signup)
//   - sidebar "New group" link if a logged-in user wants to spin up
//     another group
//
// The destination for this screen used to be /init (GroupInitView, 3-card
// accordion). With ghost deprecation, the join card was already the
// wrong surface for a logged-in user — share-CTA is the public path.
// So /init is gone and its tenant-list concern moves to the sidebar.
export default function NewTenantPage() {
  const router = useRouter();
  const { t } = useLocale();
  const [name, setName] = useState("");
  const [pin, setPin] = useState("");
  const [isCreating, setIsCreating] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    if (pin.length > 0 && pin.length !== 6) {
      toast.error(t("settings.pin.desc") || "PIN must be exactly 6 digits");
      return;
    }
    try {
      setIsCreating(true);
      const tenant = await tenantApi.create({
        name: name.trim(),
        pin: pin.trim() || undefined,
      });
      toast.success(t("home.toast.groupCreated"));
      // Route the new owner through telegram-link onboarding, mirroring
      // the share-flow path. They can skip straight to the dashboard from
      // the telegram-link page.
      router.push(`/t/${tenant.id}/telegram-link`);
      router.refresh();
    } catch (error) {
      if (
        error instanceof ApiError &&
        error.status === 403 &&
        error.message === "email_not_verified"
      ) {
        toast.error(t("auth.error.emailNotVerified"));
        router.push("/verify-email");
      } else {
        toast.error(t("home.toast.createFailed"));
      }
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto px-4 py-12 space-y-8">
      <div className="space-y-2">
        <p className="text-[11px] font-bold tracking-[0.18em] uppercase text-primary">
          {t("home.title")}
        </p>
        <h1 className="text-3xl font-heading font-black tracking-tight">
          {t("home.createNewGroup")}
        </h1>
        <p className="text-muted-foreground">{t("home.createDesc")}</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="space-y-2">
          <Label htmlFor="groupName">
            {t("settings.group.name") || "Group name"} *
          </Label>
          <Input
            id="groupName"
            placeholder={t("home.groupNamePlaceholder")}
            value={name}
            onChange={(e) => setName(e.target.value)}
            disabled={isCreating}
            required
            data-testid="new-group-name"
          />
        </div>

        <div className="space-y-2">
          <Label
            htmlFor="groupPin"
            className="flex items-center justify-between"
          >
            <span>
              {t("home.pinLabel")}{" "}
              <span className="text-xs font-normal text-muted-foreground">
                (Optional)
              </span>
            </span>
            {pin.length > 0 ? (
              <span className="text-xs text-muted-foreground font-mono">
                {pin.length}/6
              </span>
            ) : null}
          </Label>
          <Input
            id="groupPin"
            type="password"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={6}
            placeholder={
              t("home.pinPlaceholder") || "6-digit PIN (e.g. 123456)"
            }
            value={pin}
            onChange={(e) => {
              const value = e.target.value.replace(/\D/g, "").slice(0, 6);
              setPin(value);
            }}
            disabled={isCreating}
            className="font-mono text-center tracking-[0.5em] text-lg max-w-[220px]"
            data-testid="new-group-pin"
          />
          <p className="text-xs text-muted-foreground">
            {t("settings.pin.desc") ||
              "Add an extra layer of security by requiring a 6-digit PIN for new members."}
          </p>
        </div>

        <Button
          type="submit"
          className="w-full h-11 font-bold"
          disabled={
            isCreating || !name.trim() || (pin.length > 0 && pin.length !== 6)
          }
          data-testid="new-group-submit"
        >
          {isCreating ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              {t("settings.common.saving") || "Creating…"}
            </>
          ) : (
            <>
              <Plus className="mr-2 h-4 w-4" />
              {t("home.create")}
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
