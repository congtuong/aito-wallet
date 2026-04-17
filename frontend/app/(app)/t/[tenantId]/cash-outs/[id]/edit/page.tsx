"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { cashOutApi } from "@/lib/api";
import { CashOutForm } from "@/components/CashOutForm";
import { ArrowLeft, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type {
  CashOutResponse,
  CashOutUpdate,
  CashOutCreate,
} from "@/lib/types";

interface EditCashOutPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function EditCashOutPage({ params }: EditCashOutPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
  const [cashOut, setCashOut] = useState<CashOutResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    cashOutApi
      .get(id)
      .then((data) => {
        if (data.status !== "open") {
          toast.error("Only open cash outs can be edited");
          router.push(`/t/${tenantId}/cash-outs/${id}`);
          return;
        }
        setCashOut(data);
      })
      .catch((error) => {
        toast.error("Failed to load cash out");
        console.error(error);
      })
      .finally(() => setIsLoading(false));
  }, [id, tenantId, router]);

  const handleSubmit = async (data: CashOutCreate | CashOutUpdate) => {
    try {
      await cashOutApi.update(id, data as CashOutUpdate);
      toast.success("Cash out updated successfully");
      router.push(`/t/${tenantId}/cash-outs/${id}`);
    } catch (error) {
      toast.error("Failed to update cash out");
      throw error;
    }
  };

  if (isLoading) {
    return (
      <div className="mx-auto flex w-full max-w-6xl items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!cashOut) {
    return (
      <div className="mx-auto w-full max-w-6xl py-8 text-center">
        <p className="text-muted-foreground">Cash out not found</p>
        <Button
          variant="outline"
          className="mt-4"
          onClick={() => router.back()}
        >
          Go Back
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6">
      <div className="flex items-center gap-4">
        <Button variant="ghost" size="icon" onClick={() => router.back()}>
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Edit Cash Out</h1>
          <p className="text-muted-foreground">Modify group expense details</p>
        </div>
      </div>

      <CashOutForm
        tenantId={tenantId}
        initialData={cashOut}
        onSubmit={handleSubmit}
        onCancel={() => router.back()}
      />
    </div>
  );
}
