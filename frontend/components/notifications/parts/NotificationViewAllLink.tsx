"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";

interface NotificationViewAllLinkProps {
  tenantId?: string;
}

export function NotificationViewAllLink({ tenantId }: NotificationViewAllLinkProps) {
  return (
    <div className="p-2">
      <Link
        href={tenantId ? `/t/${tenantId}/notifications` : "/notifications"}
        className={cn(
          buttonVariants({ variant: "ghost" }),
          "w-full h-10 rounded-xl text-xs font-bold hover:bg-primary/5 flex items-center justify-center"
        )}
      >
        View All Activity
      </Link>
    </div>
  );
}
