"use client";

import { use, useEffect, useState, useRef } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import { ArrowLeft, UserPlus } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { MemberForm } from "@/components/MemberForm";
import { memberApi } from "@/lib/api";
import type { MemberCreate } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";
import { E } from "@/lib/motion/tokens";

export default function NewMemberPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const router = useRouter();
  const { tenantId } = use(params);
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [formData] = useState<MemberCreate>({
    name: "",
    phone: "",
    role: "member",
  });

  useEffect(() => {
    const ctx = gsap.context(() => {
      gsap.from(".animate-header", {
        y: -20,
        opacity: 0,
        duration: 0.6,
        ease: E.expo,
      });
      gsap.from(".animate-form", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.2,
        ease: E.expo,
      });
    }, containerRef);
    return () => ctx.revert();
  }, []);

  const handleSubmit = async (data: MemberCreate) => {
    await memberApi.create(tenantId, data);
    router.push(`/t/${tenantId}/members`);
  };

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
              <UserPlus className="h-8 w-8 text-primary" />
              {t("members.new.title")}
            </h1>
            <p className="text-muted-foreground font-medium italic">
              {t("members.new.subtitle")}
            </p>
          </div>
        </div>
      </div>

      <div className="animate-form">
        <MemberForm
          initialData={formData}
          title={t("members.form.info")}
          submitLabel={t("members.form.create")}
          onSubmit={(data) => handleSubmit(data as MemberCreate)}
          onCancel={() => router.push(`/t/${tenantId}/members`)}
        />
      </div>
    </div>
  );
}
