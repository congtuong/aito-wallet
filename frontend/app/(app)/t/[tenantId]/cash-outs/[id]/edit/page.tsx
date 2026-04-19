"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { cashOutApi, memberApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { CashOutForm } from "@/components/CashOutForm";
import { ArrowLeft, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type {
  CashOutResponse,
  CashOutUpdate,
  CashOutCreate,
  MemberResponse,
} from "@/lib/types";

interface EditCashOutPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function EditCashOutPage({ params }: EditCashOutPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
  const { user } = useAuth();
  const [cashOut, setCashOut] = useState<CashOutResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const currentTenantMember = findCurrentTenantMember(members, user?.id);

  const isAuthorized =
    !cashOut || !currentTenantMember
      ? true
      : cashOut.paid_by === currentTenantMember.id ||
        currentTenantMember.role === "owner" ||
        currentTenantMember.role === "admin";

  useEffect(() => {
    if (cashOut && currentTenantMember && !isAuthorized) {
      toast.error("You don't have permission to edit this cash out");
      router.push(`/t/${tenantId}/cash-outs/${id}`);
    }
  }, [cashOut, currentTenantMember, isAuthorized, tenantId, id, router]);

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

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then((membersData) => {
        setMembers(membersData);
      })
      .catch((error) => {
        console.error(error);
      });
  }, [tenantId]);

  const handleSubmit = async (data: CashOutCreate | CashOutUpdate) => {
    if (!currentTenantMember) return;

    try {
      await cashOutApi.update(
        id,
        currentTenantMember.id,
        data as CashOutUpdate,
      );
      toast.success("Cash out updated successfully");
      router.push(`/t/${tenantId}/cash-outs/${id}`);
    } catch (error) {
      toast.error("Failed to update cash out");
      throw error;
    }
  };

  if (isLoading) {
    return (
      <div className="flex w-full items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!cashOut) {
    return (
      <div className="w-full py-8 text-center">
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
    <div className="w-full space-y-6">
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
