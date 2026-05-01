"use client";

import { use, useEffect, useRef, useState, useCallback } from "react";
import gsap from "gsap";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { memberApi } from "@/lib/api";
import type { MemberResponse } from "@/lib/types";
import { BalanceBadge } from "@/components/BalanceBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import {
  Plus,
  Pencil,
  Trash2,
  Loader2,
  Lock as LockIcon,
  Share2,
  Users as UsersIcon,
  Search,
} from "lucide-react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";

export default function MembersPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const { tenantId } = use(params);
  const containerRef = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  const [searchQuery, setSearchQuery] = useState("");

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) => memberApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const filteredMembers = members.items.filter(
    (m) =>
      m.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      m.phone?.includes(searchQuery),
  );

  useEffect(() => {
    if (members.loading || hasAnimated.current) return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.from(".animate-header", {
        y: -20,
        opacity: 0,
        duration: 0.6,
        ease: "power3.out",
      });
      gsap.from(".animate-table", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.2,
        ease: "power3.out",
      });
    }, containerRef);
    return () => ctx.revert();
  }, [members.loading]);

  const handleDelete = async (memberId: string) => {
    if (!confirm("Are you sure you want to delete this member?")) return;

    try {
      await memberApi.delete(tenantId, memberId);
      members.refresh();
      toast.success("Member removed successfully");
    } catch (error) {
      console.error("Failed to delete member:", error);
      toast.error("Failed to remove member");
    }
  };

  if (members.loading && members.items.length === 0) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-8 pb-20">
      {/* Premium Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-white p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
            <UsersIcon className="h-8 w-8 text-primary" />
            Community
          </h1>
          <p className="text-muted-foreground font-medium">
            Manage your team members, roles, and group balances.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <Button
            variant="outline"
            className="h-14 px-6 rounded-2xl border-primary/10 font-bold bg-white hover:bg-slate-50 text-indigo-600"
            onClick={() => {
              const url = `${window.location.origin}/t/${tenantId}/share`;
              navigator.clipboard.writeText(url);
              toast.success("Copied group share link!");
            }}
          >
            <Share2 className="mr-2 h-5 w-5" />
            Share Link
          </Button>

          <Link
            href={`/t/${tenantId}/members/new`}
            className="flex-1 md:flex-none"
          >
            <Button className="h-14 px-6 rounded-2xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/20 hover:scale-105 transition-transform w-full">
              <Plus className="mr-2 h-5 w-5" />
              Add Member
            </Button>
          </Link>
        </div>
      </div>

      {/* Search and Filters */}
      <div className="animate-table flex flex-col md:flex-row gap-4 items-center justify-between">
        <div className="relative w-full md:w-96">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search members by name or phone..."
            className="pl-12 h-12 rounded-xl border-primary/5 bg-white shadow-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-2 text-xs font-black uppercase tracking-widest text-muted-foreground">
          <span className="bg-primary/10 text-primary px-3 py-1 rounded-full">
            {members.items.length} Total
          </span>
          <span className="bg-emerald-500/10 text-emerald-600 px-3 py-1 rounded-full">
            {members.items.filter((m) => m.balance >= 0).length} Positive
          </span>
          <span className="bg-destructive/10 text-destructive px-3 py-1 rounded-full">
            {members.items.filter((m) => m.balance < 0).length} In Debt
          </span>
        </div>
      </div>

      {/* Members List Section */}
      <Card className="animate-table rounded-[2.5rem] border-primary/5 shadow-sm overflow-hidden bg-white">
        <CardContent className="p-0">
          {/* Desktop Table View */}
          <div className="hidden md:block max-h-[60vh] overflow-y-auto custom-scrollbar">
            <div key={members.page} className="overflow-x-auto animate-page-in">
              <Table>
                <TableHeader className="bg-slate-50 sticky top-0 z-10 shadow-sm">
                  <TableRow className="border-none">
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      Name
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      Phone
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground">
                      Role
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground text-right">
                      Balance
                    </TableHead>
                    <TableHead className="px-8 py-4 text-[10px] uppercase font-black tracking-widest text-muted-foreground text-right">
                      Actions
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredMembers.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={5} className="h-64 text-center">
                        <div className="flex flex-col items-center gap-4">
                          <UsersIcon className="h-12 w-12 text-muted-foreground/20" />
                          <p className="text-muted-foreground font-medium italic">
                            No members found matching your search.
                          </p>
                        </div>
                      </TableCell>
                    </TableRow>
                  ) : (
                    filteredMembers.map((member) => (
                      <TableRow
                        key={member.id}
                        className="group hover:bg-slate-50/50 transition-colors border-slate-100"
                      >
                        <TableCell className="px-8 py-4 font-bold text-base">
                          {member.name}
                        </TableCell>
                        <TableCell className="px-8 py-4 font-medium text-muted-foreground">
                          {member.phone || "-"}
                        </TableCell>
                        <TableCell className="px-8 py-4">
                          <Badge
                            variant="outline"
                            className="capitalize rounded-lg px-3 py-1 border-primary/10 bg-primary/5 text-primary font-bold"
                          >
                            {member.role}
                          </Badge>
                        </TableCell>
                        <TableCell className="px-8 py-4 text-right">
                          <BalanceBadge balance={member.balance} />
                        </TableCell>
                        <TableCell className="px-8 py-4 text-right">
                          <div className="flex justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-xl hover:bg-amber-50 hover:text-amber-600 transition-colors"
                              title="Reset PIN"
                              onClick={async () => {
                                if (confirm(`Reset PIN for ${member.name}?`)) {
                                  await memberApi.update(tenantId, member.id, {
                                    pin: null,
                                  });
                                  toast.success("PIN reset successfully");
                                  members.refresh();
                                }
                              }}
                            >
                              <LockIcon className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-xl hover:bg-primary/10 hover:text-primary transition-colors"
                              onClick={() =>
                                router.push(
                                  `/t/${tenantId}/members/${member.id}/edit`,
                                )
                              }
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="rounded-xl hover:bg-destructive/10 hover:text-destructive transition-colors"
                              onClick={() => handleDelete(member.id)}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </div>
          </div>

          {/* Mobile Card View */}
          <div className="md:hidden divide-y divide-slate-100 max-h-[60vh] overflow-y-auto custom-scrollbar p-4 space-y-4">
            {filteredMembers.length === 0 ? (
              <div className="flex flex-col items-center gap-4 py-12">
                <UsersIcon className="h-12 w-12 text-muted-foreground/20" />
                <p className="text-muted-foreground font-medium italic text-center">
                  No members found matching your search.
                </p>
              </div>
            ) : (
              filteredMembers.map((member) => (
                <div
                  key={member.id}
                  className="bg-slate-50/30 rounded-2xl p-5 space-y-4 animate-page-in border border-primary/5 shadow-sm"
                >
                  <div className="flex justify-between items-start">
                    <div className="min-w-0">
                      <h3 className="font-black text-lg truncate">
                        {member.name}
                      </h3>
                      <p className="text-xs font-medium text-muted-foreground">
                        {member.phone || "No phone recorded"}
                      </p>
                    </div>
                    <BalanceBadge balance={member.balance} />
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-primary/5">
                    <Badge
                      variant="outline"
                      className="capitalize rounded-lg px-3 py-1 border-primary/10 bg-primary/5 text-primary font-bold text-[10px]"
                    >
                      {member.role}
                    </Badge>

                    <div className="flex gap-1">
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9 rounded-xl hover:bg-amber-50 hover:text-amber-600 transition-colors"
                        onClick={async () => {
                          if (confirm(`Reset PIN for ${member.name}?`)) {
                            await memberApi.update(tenantId, member.id, {
                              pin: null,
                            });
                            toast.success("PIN reset successfully");
                            members.refresh();
                          }
                        }}
                      >
                        <LockIcon className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9 rounded-xl hover:bg-primary/10 hover:text-primary transition-colors"
                        onClick={() =>
                          router.push(
                            `/t/${tenantId}/members/${member.id}/edit`,
                          )
                        }
                      >
                        <Pencil className="h-4 w-4" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-9 w-9 rounded-xl hover:bg-destructive/10 hover:text-destructive transition-colors"
                        onClick={() => handleDelete(member.id)}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </CardContent>
      </Card>

      <PaginationControls
        currentPage={members.page}
        totalPages={members.totalPages}
        onPageChange={members.setPage}
        pageSize={members.pageSize}
        onPageSizeChange={members.setPageSize}
      />
    </div>
  );
}
