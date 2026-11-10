"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/members/ui/button";
import { cn } from "@/components/parts/helpers/utils";

export function NotificationViewAllLink() {
  return (
    <div className="p-2">
      <Link
        href="/notifications"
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
