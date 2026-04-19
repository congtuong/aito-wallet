"use client";

import { use, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { memberApi, paymentApi, transferApi } from "@/lib/api";
import type {
  MemberResponse,
  PaymentResponse,
  TransferResponse,
} from "@/lib/types";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { BankTransferQrCard } from "@/components/transactions/BankTransferQrCard";
import { TransactionForm } from "@/components/transactions/TransactionForm";
import TransactionHistoryTable from "@/components/transactions/TransactionHistoryTable";
import gsap from "gsap";

export default function PaymentsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [payments, setPayments] = useState<PaymentResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);

  const currentTenantMember = useMemo(
    () => findCurrentTenantMember(members, user?.id),
    [members, user?.id],
  );

  const initialTransferId = searchParams.get("transferId") || undefined;

  const loadPage = useCallback(() => {
    setIsLoading(true);

    Promise.all([
      memberApi.list(tenantId),
      transferApi.list(tenantId),
      paymentApi.list(tenantId),
    ])
      .then(([membersData, transfersData, paymentsData]) => {
        setMembers(membersData);
        setTransfers(transfersData);
        setPayments(paymentsData);
      })
      .catch(() => console.error("Failed to load data"))
      .finally(() => setIsLoading(false));
  }, [tenantId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadPage();
  }, [loadPage]);

  useEffect(() => {
    if (!containerRef.current) return;
    gsap.fromTo(
      containerRef.current.querySelectorAll("[data-payments-card]"),
      { opacity: 0, y: 16 },
      { opacity: 1, y: 0, duration: 0.35, stagger: 0.08, ease: "power2.out" },
    );
  }, [isLoading]);

  return (
    <div ref={containerRef} className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">
          Payments & Transfers
        </h1>
        <p className="text-muted-foreground">
          Record payments, manage transfers, and generate Bank QR
        </p>
      </div>

      <Tabs defaultValue="qr" className="w-full">
        <TabsList>
          <TabsTrigger value="qr">Bank Transfer QR</TabsTrigger>
          <TabsTrigger value="transaction">New Transaction</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
        </TabsList>

        <TabsContent value="qr" data-payments-card>
          <BankTransferQrCard
            tenantId={tenantId}
            members={members}
            transfers={transfers}
            currentTenantMember={currentTenantMember}
            initialTransferId={initialTransferId}
            onSuccess={loadPage}
          />
        </TabsContent>

        <TabsContent
          value="transaction"
          className="space-y-4"
          data-payments-card
        >
          <TransactionForm
            tenantId={tenantId}
            members={members}
            mode="topup"
            onSuccess={loadPage}
          />
          <TransactionForm
            tenantId={tenantId}
            members={members}
            mode="transfer"
            onSuccess={loadPage}
          />
        </TabsContent>

        <TabsContent value="history" data-payments-card>
          <TransactionHistoryTable
            payments={payments}
            transfers={transfers}
            members={members}
            isLoading={isLoading}
            tenantId={tenantId}
            currentTenantMember={currentTenantMember}
            onRefresh={loadPage}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}
