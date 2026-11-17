import { ArrowLeft, Loader2, Mail, Phone, UserRound } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import { PageHero } from "@/components/layouts/PageHero";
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
    <header>
      <PageHero
        icon={<UserRound className="h-5 w-5" />}
        title={member.name}
        actions={
          <>
            <Badge variant="outline" className="rounded-md px-2 py-0.5">
              {t(`members.role.${member.role}`)}
            </Badge>
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <Link href={`/t/${tenantId}/members`}>
              <Button variant="outline" className="h-9 rounded-lg">
                <ArrowLeft className="mr-2 h-4 w-4" />
                {t("members.edit.backToMembers")}
              </Button>
            </Link>
          </>
        }
      >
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
        </div>
      </PageHero>
    </header>
  );
}
