"use client";

import { use, useState } from "react";
import { useRouter } from "next/navigation";
import { memberApi } from "@/lib/api";
import type { MemberCreate } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { MemberForm } from "@/components/MemberForm";

export default function NewMemberPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const { tenantId } = use(params);

  const [formData] = useState<MemberCreate>({
    name: "",
    phone: "",
    role: "member",
  });

  const handleSubmit = async (data: MemberCreate) => {
    await memberApi.create(tenantId, data);
    router.push(`/t/${tenantId}/members`);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link href={`/t/${tenantId}/members`}>
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Add Member</h1>
          <p className="text-muted-foreground">
            Add a new member to your team.
          </p>
        </div>
      </div>

      <MemberForm
        initialData={formData}
        title="Member Information"
        submitLabel="Create Member"
        onSubmit={(data) => handleSubmit(data as MemberCreate)}
        onCancel={() => router.push(`/t/${tenantId}/members`)}
      />
    </div>
  );
}
