"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { cashOutApi } from "@/lib/api";
import { CashOutForm } from "@/components/CashOutForm";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { CashOutCreate, CashOutUpdate } from "@/lib/types";

interface NewCashOutPageProps {
  params: Promise<{ tenantId: string }>;
}

export default function NewCashOutPage({ params }: NewCashOutPageProps) {
  const { tenantId } = use(params);
  const router = useRouter();

  const handleSubmit = async (data: CashOutCreate | CashOutUpdate) => {
    try {
      const createData = data as CashOutCreate;
      await cashOutApi.create(tenantId, createData.paid_by, createData);
      toast.success("Cash out created successfully");
      router.push(`/t/${tenantId}/cash-outs`);
    } catch (error) {
      toast.error("Failed to create cash out");
      throw error;
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-center gap-4">
        <Button variant="ghost" size="icon" onClick={() => router.back()}>
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">New Cash Out</h1>
          <p className="text-muted-foreground">Create a new group expense</p>
        </div>
      </div>

      <CashOutForm
        tenantId={tenantId}
        onSubmit={handleSubmit}
        onCancel={() => router.back()}
      />
    </div>
  );
}
