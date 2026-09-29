import { ArrowLeft, Loader2, Phone, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { GhostBadge } from "./GhostBadge";
import { LinkedUserPill } from "./LinkedUserPill";
import type { MemberResponse } from "@/lib/types";

interface Props {
  tenantId: string;
  member: MemberResponse;
  loading?: boolean;
}

export function MemberDetailHeader({ tenantId, member, loading }: Props) {
  const isGhost = member.user_id === null || member.user_id === undefined;
  return (
    <header className="space-y-3">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Button
          asChild
          variant="ghost"
          size="sm"
          className="h-8 rounded-md -ml-2"
        >
          <Link href={`/t/${tenantId}/members`}>
            <ArrowLeft className="mr-1.5 h-3.5 w-3.5" />
            Members
          </Link>
        </Button>
      </div>
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 bg-card p-5 md:p-6 rounded-xl border border-border">
        <div className="space-y-2 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h1 className="text-2xl font-semibold tracking-tight truncate">
              {member.name}
            </h1>
            {isGhost && <GhostBadge />}
            {!isGhost && (
              <Badge variant="outline" className="rounded-md gap-1">
                <ShieldCheck className="h-3 w-3" />
                Linked
              </Badge>
            )}
            {member.linked_user && (
              <LinkedUserPill user={member.linked_user} />
            )}
          </div>
          <div className="flex items-center gap-3 text-sm text-muted-foreground">
            {member.phone && (
              <span className="flex items-center gap-1">
                <Phone className="h-3.5 w-3.5" />
                {member.phone}
              </span>
            )}
            <Badge
              variant="outline"
              className="capitalize rounded-md px-2 py-0.5 border-border bg-muted/50 text-foreground"
            >
              {member.role}
            </Badge>
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          </div>
        </div>
      </div>
    </header>
  );
}
