"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { recurringApi } from "@/lib/api";
import { RecurringCashOutForm } from "@/components/RecurringCashOutForm";
import { Button } from "@/components/ui/button";
import { ArrowLeft, Loader2 } from "lucide-react";
import { useLocale } from "@/lib/locale-context";
import type {
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
} from "@/lib/types";

interface EditRecurringPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function EditRecurringPage({ params }: EditRecurringPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
  const { t } = useLocale();
  const [recurring, setRecurring] = useState<RecurringCashOutResponse | null>(
    null,
  );
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    recurringApi
      .get(tenantId, id)
      .then(setRecurring)
      .catch(() => toast.error(t("recurring.edit.loadFailed")))
      .finally(() => setIsLoading(false));
  }, [id, tenantId, t]);

  const handleSubmit = async (data: RecurringCashOutUpdate) => {
    await recurringApi.update(tenantId, id, data);
    toast.success(t("recurring.edit.updateSuccess"));
    router.push(`/t/${tenantId}/recurring`);
  };

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!recurring) {
    return (
      <div className="space-y-4 text-center">
        <p className="text-muted-foreground">{t("recurring.edit.notFound")}</p>
        <Button
          variant="outline"
          onClick={() => router.push(`/t/${tenantId}/recurring`)}
        >
          {t("recurring.edit.back")}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => router.push(`/t/${tenantId}/recurring`)}
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            {t("recurring.edit.title")}
          </h1>
          <p className="text-muted-foreground">
            {t("recurring.edit.subtitle")}
          </p>
        </div>
      </div>

      <RecurringCashOutForm
        tenantId={tenantId}
        initialData={recurring}
        onSubmit={(data) => handleSubmit(data as RecurringCashOutUpdate)}
        onCancel={() => router.push(`/t/${tenantId}/recurring`)}
      />
    </div>
  );
}
