"use client";

import { use, useEffect, useState, useRef } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import gsap from "gsap";
import { ArrowLeft, Loader2, UserCog, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/lib/api";
import type { MemberResponse, MemberUpdate } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";

interface EditMemberPageProps {
  params: Promise<{ tenantId: string; id: string }>;
}

export default function EditMemberPage({ params }: EditMemberPageProps) {
  const { tenantId, id } = use(params);
  const router = useRouter();
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);
  const [member, setMember] = useState<MemberResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    memberApi
      .list(tenantId)
      .then((res) => {
        setMember(
          res.items.find((currentMember) => currentMember.id === id) ?? null,
        );
      })
      .finally(() => setIsLoading(false));
  }, [id, tenantId]);

  useEffect(() => {
    if (!isLoading && member) {
      const ctx = gsap.context(() => {
        gsap.from(".animate-header", {
          y: -20,
          opacity: 0,
          duration: 0.6,
          ease: "power3.out",
        });
        gsap.from(".animate-form", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.2,
          ease: "power3.out",
        });
      }, containerRef);
      return () => ctx.revert();
    }
  }, [isLoading, member]);

  const handleSubmit = async (data: MemberUpdate) => {
    await memberApi.update(tenantId, id, data);
    router.push(`/t/${tenantId}/members`);
  };

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (!member) {
    return (
      <div className="space-y-4 text-center py-20">
        <div className="inline-flex h-16 w-16 items-center justify-center rounded-2xl bg-destructive/5 text-destructive mb-4">
          <ShieldCheck className="h-8 w-8" />
        </div>
        <h2 className="text-2xl font-bold tracking-tight text-foreground">
          {t("members.edit.notFound")}
        </h2>
        <p className="text-muted-foreground">
          {t("members.edit.notFoundDesc")}
        </p>
        <Button
          variant="outline"
          className="rounded-xl border-primary/10"
          onClick={() => router.push(`/t/${tenantId}/members`)}
        >
          {t("members.edit.backToMembers")}
        </Button>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="max-w-4xl mx-auto space-y-8 pb-20">
      {/* Premium Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="flex items-center gap-6">
          <Link href={`/t/${tenantId}/members`}>
            <Button
              variant="ghost"
              size="icon"
              className="h-12 w-12 rounded-2xl bg-muted hover:bg-muted/80 transition-all border border-border"
            >
              <ArrowLeft className="h-5 w-5" />
            </Button>
          </Link>
          <div className="space-y-1">
            <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
              <UserCog className="h-8 w-8 text-primary" />
              {t("members.edit.title")}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {t("members.edit.subtitle")}
            </p>
          </div>
        </div>
      </div>

      {/* Form Section */}
      <div className="animate-form">
        <MemberForm
          initialData={{
            name: member.name,
            phone: member.phone ?? "",
            role: member.role,
          }}
          title={t("members.form.info")}
          submitLabel={t("members.form.save")}
          onSubmit={(data) => handleSubmit(data as MemberUpdate)}
          onCancel={() => router.push(`/t/${tenantId}/members`)}
        />
      </div>
    </div>
  );
}
