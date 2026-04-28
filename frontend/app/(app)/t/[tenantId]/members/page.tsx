"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { memberApi } from "@/lib/api";
import type { MemberResponse } from "@/lib/types";
import { BalanceBadge } from "@/components/BalanceBadge";
import { Button } from "@/components/ui/button";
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
} from "lucide-react";
import { toast } from "sonner";

export default function MembersPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const { tenantId } = use(params);

  const [isLoading, setIsLoading] = useState(true);
  const [members, setMembers] = useState<MemberResponse[]>([]);

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then(setMembers)
      .catch(() => {
        // Handle error
      })
      .finally(() => setIsLoading(false));
  }, [tenantId]);

  const handleDelete = async (memberId: string) => {
    if (!confirm("Are you sure you want to delete this member?")) return;

    try {
      await memberApi.delete(tenantId, memberId);
      setMembers(members.filter((m) => m.id !== memberId));
    } catch (error) {
      // Handle error - show toast notification
      console.error("Failed to delete member:", error);
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Members</h1>
          <p className="text-muted-foreground">
            Manage your team members and their balances.
          </p>
          <div className="mt-2 text-sm">
            <Button
              variant="outline"
              size="sm"
              className="h-8 text-indigo-600 bg-indigo-50 border-indigo-100 hover:bg-indigo-100"
              onClick={() => {
                const url = `${window.location.origin}/t/${tenantId}/share`;
                navigator.clipboard.writeText(url);
                toast.success("Copied group share link!");
              }}
            >
              <Share2 className="mr-2 h-3 w-3" />
              Copy Group Share Link
            </Button>
          </div>
        </div>
        <Link href={`/t/${tenantId}/members/new`}>
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            Add Member
          </Button>
        </Link>
      </div>

      {/* Members Table */}
      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Phone</TableHead>
              <TableHead>Role</TableHead>
              <TableHead className="text-right">Balance</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {members.length === 0 ? (
              <TableRow>
                <TableCell colSpan={5} className="h-24 text-center">
                  <div className="flex flex-col items-center gap-2">
                    <p className="text-muted-foreground">No members found</p>
                    <Link href={`/t/${tenantId}/members/new`}>
                      <Button variant="outline" size="sm">
                        <Plus className="mr-2 h-4 w-4" />
                        Add your first member
                      </Button>
                    </Link>
                  </div>
                </TableCell>
              </TableRow>
            ) : (
              members.map((member) => (
                <TableRow key={member.id}>
                  <TableCell className="font-medium">{member.name}</TableCell>
                  <TableCell>{member.phone || "-"}</TableCell>
                  <TableCell>
                    <Badge variant="outline" className="capitalize">
                      {member.role}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <BalanceBadge balance={member.balance} />
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-2">
                      <Button
                        variant="ghost"
                        size="icon"
                        title="Reset PIN"
                        onClick={async () => {
                          if (confirm(`Reset PIN for ${member.name}?`)) {
                            await memberApi.update(tenantId, member.id, {
                              pin: null,
                            });
                            toast.success("PIN reset successfully");
                            setMembers(
                              members.map((m) =>
                                m.id === member.id
                                  ? { ...m, has_pin: false }
                                  : m,
                              ),
                            );
                          }
                        }}
                      >
                        <LockIcon className="h-4 w-4 text-amber-500" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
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
                        onClick={() => handleDelete(member.id)}
                      >
                        <Trash2 className="h-4 w-4 text-destructive" />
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
  );
}
