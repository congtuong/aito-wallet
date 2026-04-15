"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import { cashOutApi, memberApi, formatVnd } from "@/lib/api";
import type {
  CashOutResponse,
  MemberResponse,
  CashOutCategory,
  CashOutStatus,
} from "@/lib/types";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { Plus } from "lucide-react";

interface CashOutsPageProps {
  params: Promise<{ tenantId: string }>;
}

const CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];
const STATUSES: CashOutStatus[] = ["open", "closed", "cancelled"];

export default function CashOutsPage({ params }: CashOutsPageProps) {
  const { tenantId } = use(params);
  const router = useRouter();
  const [cashOuts, setCashOuts] = useState<CashOutResponse[]>([]);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");

  useEffect(() => {
    Promise.all([cashOutApi.list(tenantId), memberApi.list(tenantId)])
      .then(([cashOutsData, membersData]) => {
        setCashOuts(cashOutsData);
        setMembers(membersData);
      })
      .catch(console.error)
      .finally(() => setIsLoading(false));
  }, [tenantId]);

  const filteredCashOuts = cashOuts.filter((co) => {
    if (statusFilter !== "all" && co.status !== statusFilter) return false;
    if (categoryFilter !== "all" && co.category !== categoryFilter)
      return false;
    return true;
  });

  const getMemberName = (memberId: string) => {
    const member = members.find((m) => m.id === memberId);
    return member?.name || "Unknown";
  };

  const getStatusVariant = (status: CashOutStatus) => {
    switch (status) {
      case "open":
        return "default";
      case "closed":
        return "secondary";
      case "cancelled":
        return "outline";
      default:
        return "outline";
    }
  };

  const getStatusColor = (status: CashOutStatus) => {
    switch (status) {
      case "open":
        return "bg-blue-500/10 text-blue-500 border-blue-500/20";
      case "closed":
        return "bg-green-500/10 text-green-500 border-green-500/20";
      case "cancelled":
        return "bg-gray-500/10 text-gray-500 border-gray-500/20";
      default:
        return "";
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Cash Outs</h1>
          <p className="text-muted-foreground">
            Manage group expenses and track payments
          </p>
        </div>
        <Button onClick={() => router.push(`/t/${tenantId}/cash-outs/new`)}>
          <Plus className="mr-2 h-4 w-4" />
          New Cash Out
        </Button>
      </div>

      <div className="flex gap-4">
        <div className="space-y-2">
          <Label htmlFor="status-filter">Status</Label>
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger id="status-filter" className="w-[180px]">
              <SelectValue placeholder="Filter by status" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Statuses</SelectItem>
              {STATUSES.map((status) => (
                <SelectItem key={status} value={status}>
                  {status.charAt(0).toUpperCase() + status.slice(1)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-2">
          <Label htmlFor="category-filter">Category</Label>
          <Select value={categoryFilter} onValueChange={setCategoryFilter}>
            <SelectTrigger id="category-filter" className="w-[180px]">
              <SelectValue placeholder="Filter by category" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Categories</SelectItem>
              {CATEGORIES.map((category) => (
                <SelectItem key={category} value={category}>
                  {category.charAt(0).toUpperCase() + category.slice(1)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {isLoading ? (
        <div className="text-center py-8 text-muted-foreground">Loading...</div>
      ) : (
        <div className="rounded-md border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Title</TableHead>
                <TableHead>Category</TableHead>
                <TableHead>Amount</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Paid By</TableHead>
                <TableHead>Created</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredCashOuts.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={7}
                    className="text-center text-muted-foreground"
                  >
                    No cash outs found
                  </TableCell>
                </TableRow>
              ) : (
                filteredCashOuts.map((cashOut) => (
                  <TableRow
                    key={cashOut.id}
                    className="cursor-pointer hover:bg-muted/50"
                    onClick={() =>
                      router.push(`/t/${tenantId}/cash-outs/${cashOut.id}`)
                    }
                  >
                    <TableCell className="font-medium">
                      {cashOut.title}
                    </TableCell>
                    <TableCell>
                      {cashOut.category.charAt(0).toUpperCase() +
                        cashOut.category.slice(1)}
                    </TableCell>
                    <TableCell>{formatVnd(cashOut.total_amount)}</TableCell>
                    <TableCell>
                      <Badge
                        className={getStatusColor(cashOut.status)}
                        variant={getStatusVariant(cashOut.status)}
                      >
                        {cashOut.status.charAt(0).toUpperCase() +
                          cashOut.status.slice(1)}
                      </Badge>
                    </TableCell>
                    <TableCell>{getMemberName(cashOut.paid_by)}</TableCell>
                    <TableCell>
                      {new Date(cashOut.created_at).toLocaleDateString()}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          router.push(`/t/${tenantId}/cash-outs/${cashOut.id}`);
                        }}
                      >
                        View
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
