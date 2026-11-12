"use client";

import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { LogOut, Trash2 } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Separator } from "@/components/settings/ui/separator";
import { tenantApi } from "@/components/settings/api/tenant";
import { useLocale } from "@/components/members/context/locale-context";
import type { MemberResponse } from "@/components/members/types/member";

interface DangerZoneFormProps {
  tenantId: string;
  currentTenantMember?: MemberResponse | null;
}

export function DangerZoneForm({
  tenantId,
  currentTenantMember,
}: DangerZoneFormProps) {
  const { t } = useLocale();
  const router = useRouter();

  async function handleLeaveGroup() {
    if (!confirm(t("settings.confirm.leave"))) {
      return;
    }

    try {
      await tenantApi.leave(tenantId);
      toast.success(t("settings.toast.leftGroup"));
      router.push("/t/new");
    } catch (error) {
      // The server explains *why* leaving is refused (outstanding balance,
      // last owner). Showing the generic toast hides the action the user needs.
      console.error("Failed to leave group:", error);
      toast.error(
        error instanceof Error && error.message
          ? error.message
          : t("settings.toast.leaveFailed"),
      );
    }
  }

  async function handleDeleteGroup() {
    if (!confirm(t("settings.confirm.deleteGroup"))) {
      return;
    }

    if (!confirm(t("settings.confirm.deleteGroup2"))) {
      return;
    }

    try {
      await tenantApi.delete(tenantId);
      toast.success(t("settings.toast.groupDeleted"));
      router.push("/t/new");
    } catch (error) {
      console.error("Failed to delete group:", error);
      toast.error(t("settings.toast.deleteGroupFailed"));
    }
  }

  const isOwner = currentTenantMember?.role === "owner";

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="font-medium">{t("settings.danger.leaveTitle")}</p>
          <p className="text-sm text-muted-foreground">
            {t("settings.danger.leaveDesc")}
          </p>
        </div>
        <Button onClick={handleLeaveGroup} variant="outline">
          <LogOut className="mr-2 h-4 w-4" />
          {t("settings.danger.leaveAction")}
        </Button>
      </div>

      {isOwner && (
        <>
          <Separator />

          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-destructive">
                {t("settings.danger.deleteTitle")}
              </p>
              <p className="text-sm text-muted-foreground">
                {t("settings.danger.deleteDesc")}
              </p>
            </div>
            <Button onClick={handleDeleteGroup} variant="destructive">
              <Trash2 className="mr-2 h-4 w-4" />
              {t("settings.danger.deleteAction")}
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
