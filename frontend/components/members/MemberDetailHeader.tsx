import { ArrowLeft, Loader2, Mail, Phone } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/members/ui/badge";
import type { MemberResponse } from "@/components/members/types/member";
import { useLocale } from "@/components/members/context/locale-context";

interface Props {
  tenantId: string;
  member: MemberResponse;
  loading?: boolean;
}

export function MemberDetailHeader({ tenantId, member, loading }: Props) {
  const { t } = useLocale();

  return (
    <header className="space-y-3">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Link
          href={`/t/${tenantId}/members`}
          className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md hover:bg-muted transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {t("members.edit.backToMembers")}
        </Link>
      </div>
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-card p-5 md:p-6 rounded-xl border border-border">
        <div className="space-y-2 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-2xl font-semibold tracking-tight truncate">
              {member.name}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            {member.phone && (
              <span className="flex items-center gap-1">
                <Phone className="h-3.5 w-3.5" />
                {member.phone}
              </span>
            )}
            {member.email && (
              <span className="flex min-w-0 items-center gap-1 break-words">
                <Mail className="h-3.5 w-3.5" />
                {member.email}
              </span>
            )}
            <Badge
              variant="outline"
              className="rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
            >
              {t(`members.role.${member.role}`)}
            </Badge>
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          </div>
        </div>
      </div>
    </header>
  );
}
