"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/lib/api";
import type { MemberResponse, MemberUpdate } from "@/lib/types";

interface EditMemberPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function EditMemberPage({ params }: EditMemberPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
  const [member, setMember] = useState<MemberResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then((members) => {
        setMember(
          members.find((currentMember) => currentMember.id === id) ?? null,
        );
      })
      .finally(() => setIsLoading(false));
  }, [id, tenantId]);

  const handleSubmit = async (data: MemberUpdate) => {
    await memberApi.update(tenantId, id, data);
    router.push(`/t/${tenantId}/members`);
  };

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!member) {
    return (
      <div className="space-y-4 text-center">
        <p className="text-muted-foreground">Member not found</p>
        <Button
          variant="outline"
          onClick={() => router.push(`/t/${tenantId}/members`)}
        >
          Back to Members
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link href={`/t/${tenantId}/members`}>
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Edit Member</h1>
          <p className="text-muted-foreground">Update team member details.</p>
        </div>
      </div>

      <MemberForm
        initialData={{
          name: member.name,
          phone: member.phone ?? "",
          role: member.role,
        }}
        title="Member Information"
        submitLabel="Save Changes"
        onSubmit={(data) => handleSubmit(data as MemberUpdate)}
        onCancel={() => router.push(`/t/${tenantId}/members`)}
      />
    </div>
  );
}
