"use client";

import { use, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { tenantApi, memberApi, cashOutApi, formatVnd } from "@/lib/api";
import type {
  TenantResponse,
  MemberResponse,
  CashOutResponse,
} from "@/lib/types";
import { DollarSign, Users, TrendingUp, Clock, Loader2 } from "lucide-react";

export default function DashboardPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);
  const cardRefs = useRef<HTMLDivElement[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [recentCashOuts, setRecentCashOuts] = useState<CashOutResponse[]>([]);

  useEffect(() => {
    Promise.allSettled([
      tenantApi.get(tenantId),
      memberApi.list(tenantId),
      cashOutApi.list(tenantId, { limit: "5" }),
    ]).then(([tenantResult, membersResult, cashOutsResult]) => {
      if (tenantResult.status === "fulfilled" && tenantResult.value) {
        setTenant(tenantResult.value);
      }
      if (
        membersResult.status === "fulfilled" &&
        Array.isArray(membersResult.value)
      ) {
        setMembers(membersResult.value);
      }
      if (
        cashOutsResult.status === "fulfilled" &&
        Array.isArray(cashOutsResult.value)
      ) {
        setRecentCashOuts(cashOutsResult.value.slice(0, 5));
      }
      setIsLoading(false);
    });
  }, [tenantId]);

  useEffect(() => {
    if (!isLoading && containerRef.current) {
      const targets = cardRefs.current.filter(Boolean);
      if (targets.length === 0) return;

      // Animate cards in with stagger
      gsap.fromTo(
        targets,
        { opacity: 0, y: 20 },
        {
          opacity: 1,
          y: 0,
          duration: 0.5,
          stagger: 0.1,
          ease: "power2.out",
        },
      );
    }
  }, [isLoading]);

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Calculate totals
  const totalBalance = members.reduce((sum, m) => sum + m.balance, 0);
  const memberCount = members.length;
  const recentPaymentsCount = recentCashOuts.length;
  const totalCashOutAmount = recentCashOuts.reduce(
    (sum, co) => sum + co.total_amount,
    0,
  );

  return (
    <div ref={containerRef} className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">
          Welcome back! Here&apos;s what&apos;s happening with{" "}
          {tenant?.name || "your tenant"}.
        </p>
      </div>

      {/* Stats Cards */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <div
          ref={(el) => {
            if (el) cardRefs.current[0] = el;
          }}
        >
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Total Balance
              </CardTitle>
              <DollarSign className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {formatVnd(totalBalance)}
              </div>
              <p className="text-xs text-muted-foreground">
                Across all members
              </p>
            </CardContent>
          </Card>
        </div>

        <div
          ref={(el) => {
            if (el) cardRefs.current[1] = el;
          }}
        >
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Members</CardTitle>
              <Users className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{memberCount}</div>
              <p className="text-xs text-muted-foreground">Active members</p>
            </CardContent>
          </Card>
        </div>

        <div
          ref={(el) => {
            if (el) cardRefs.current[2] = el;
          }}
        >
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Recent Activity
              </CardTitle>
              <Clock className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{recentPaymentsCount}</div>
              <p className="text-xs text-muted-foreground">
                Cash outs this week
              </p>
            </CardContent>
          </Card>
        </div>

        <div
          ref={(el) => {
            if (el) cardRefs.current[3] = el;
          }}
        >
          <Card className="hover:shadow-md transition-shadow">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">Total Spent</CardTitle>
              <TrendingUp className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {formatVnd(totalCashOutAmount)}
              </div>
              <p className="text-xs text-muted-foreground">
                From recent cash outs
              </p>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Recent Cash Outs */}
      <div
        ref={(el) => {
          if (el) cardRefs.current[4] = el;
        }}
      >
        <Card className="hover:shadow-md transition-shadow">
          <CardHeader>
            <CardTitle>Recent Cash Outs</CardTitle>
          </CardHeader>
          <CardContent>
            {recentCashOuts.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No recent cash outs
              </p>
            ) : (
              <div className="space-y-4">
                {recentCashOuts.map((cashOut) => (
                  <div
                    key={cashOut.id}
                    className="flex items-center justify-between rounded-lg border p-3"
                  >
                    <div>
                      <p className="font-medium">{cashOut.title}</p>
                      <p className="text-sm text-muted-foreground">
                        {new Date(cashOut.created_at).toLocaleDateString()}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold">
                        {formatVnd(cashOut.total_amount)}
                      </p>
                      <p className="text-xs text-muted-foreground capitalize">
                        {cashOut.status}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
