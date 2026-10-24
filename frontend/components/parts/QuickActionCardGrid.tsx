"use client";

import {
  ArrowRight,
  PlusCircle,
  Send,
  UserPlus,
  Wallet
} from "lucide-react";
import { cn } from "@/components/parts/helpers/utils";
import type { ActionType } from "@/components/parts/context/quick-action-context";

interface QuickActionCardGridProps {
  isAdmin: boolean;
  t: (key: string) => string;
  onSelect: (type: ActionType) => void;
}

export function QuickActionCardGrid({
  isAdmin,
  t,
  onSelect
}: QuickActionCardGridProps) {
  return (
    <div className={cn(
      "grid gap-4 pb-2",
      isAdmin ? "grid-cols-1 md:grid-cols-4" : "grid-cols-1 md:grid-cols-2"
    )}>
      <button
        onClick={() => onSelect("expense")}
        className="action-card group relative h-40 rounded-[2rem] bg-card border border-primary/10 p-5 text-left hover:border-primary/30 hover:shadow-xl hover:shadow-primary/10 transition-[box-shadow,transform] duration-300 dark:bg-card/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
      >
        <div className="h-10 w-10 rounded-xl bg-primary/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
          <PlusCircle className="h-5 w-5 text-primary" />
        </div>
        <p className="font-black text-base leading-tight mb-1">{t("quickAction.expense.cardTitle")}</p>
        <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.expense.cardDesc")}</p>
        <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-[box-shadow,transform]" />
      </button>

      <button
        onClick={() => onSelect("transfer")}
        className="action-card group relative h-40 rounded-[2rem] bg-card border border-primary/20 p-5 text-left hover:border-primary/40 hover:shadow-xl hover:shadow-primary/10 transition-[box-shadow,transform] duration-300 dark:bg-card/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
      >
        <div className="h-10 w-10 rounded-xl bg-primary/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
          <Send className="h-5 w-5 text-primary" />
        </div>
        <p className="font-black text-base leading-tight mb-1">{t("quickAction.transfer.cardTitle")}</p>
        <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.transfer.cardDesc")}</p>
        <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-[box-shadow,transform]" />
      </button>

      {isAdmin && (
        <button
          onClick={() => onSelect("topup")}
          className="action-card group relative h-40 rounded-[2rem] bg-card border border-accent/10 p-5 text-left hover:border-accent/30 hover:shadow-xl hover:shadow-accent/10 transition-[box-shadow,transform] duration-300 dark:bg-card/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          <div className="h-10 w-10 rounded-xl bg-accent/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
            <Wallet className="h-5 w-5 text-accent" />
          </div>
          <p className="font-black text-base leading-tight mb-1">{t("quickAction.topup.cardTitle")}</p>
          <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.topup.cardDesc")}</p>
          <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-[box-shadow,transform]" />
        </button>
      )}

      {isAdmin && (
        <button
          onClick={() => onSelect("member")}
          className="action-card group relative h-40 rounded-[2rem] bg-card border border-accent/20 p-5 text-left hover:border-accent/40 hover:shadow-xl hover:shadow-accent/10 transition-[box-shadow,transform] duration-300 dark:bg-card/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
        >
          <div className="h-10 w-10 rounded-xl bg-accent/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
            <UserPlus className="h-5 w-5 text-accent" />
          </div>
          <p className="font-black text-base leading-tight mb-1">{t("quickAction.member.cardTitle")}</p>
          <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.member.cardDesc")}</p>
          <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-[box-shadow,transform]" />
        </button>
      )}
    </div>
  );
}
