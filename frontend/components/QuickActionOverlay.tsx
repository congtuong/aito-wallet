"use client";

import { useState, useEffect, useRef } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import { E } from "@/lib/motion/tokens";
import { Button } from "@/components/ui/button";
import {
  PlusCircle,
  UserPlus,
  Wallet,
  X,
  ArrowRight,
  ChevronLeft,
  Loader2,
  Send
} from "lucide-react";
import gsap from "gsap";
import { CashOutForm } from "@/components/CashOutForm";
import { TransactionForm } from "@/components/transactions/TransactionForm";
import { MemberForm } from "@/components/MemberForm";
import { cashOutApi, paymentApi, memberApi } from "@/lib/api";
import { toast } from "sonner";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import type { MemberResponse } from "@/lib/types";
import { useQuickAction, type ActionType } from "@/lib/quick-action-context";
import { useLocale } from "@/lib/locale-context";


interface QuickActionOverlayProps {
  tenantId?: string;
  onSuccess?: () => void;
}

export function QuickActionOverlay({
  tenantId,
  onSuccess
}: QuickActionOverlayProps) {
  const { t } = useLocale();
  const { isOpen, close, activeType } = useQuickAction();
  const [activeAction, setActiveAction] = useState<ActionType>("none");
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [isMembersLoading, setIsMembersLoading] = useState(false);
  const { user } = useAuth();
  const formsRef = useRef<HTMLDivElement>(null);
  const contentWrapperRef = useRef<HTMLDivElement>(null);
  const [prevOpen, setPrevOpen] = useState(false);
  const [lastTenantId, setLastTenantId] = useState(tenantId);

  // Sync state during render to avoid useEffect cascading renders
  if (isOpen && !prevOpen) {
    setPrevOpen(true);
    setActiveAction(activeType);
    setIsMembersLoading(true);
  } else if (!isOpen && prevOpen) {
    setPrevOpen(false);
  }

  if (tenantId !== lastTenantId) {
    setLastTenantId(tenantId);
    if (isOpen) {
      setIsMembersLoading(true);
    }
  }

  useEffect(() => {
    if (isOpen && tenantId && isMembersLoading) {
      memberApi.list(tenantId)
        .then((data) => setMembers(data.items))
        .catch(console.error)
        .finally(() => setIsMembersLoading(false));
    }
  }, [isOpen, tenantId, isMembersLoading]);

  // Reset local state when modal is closed
  useEffect(() => {
    if (!isOpen) {
      const timer = setTimeout(() => {
        setActiveAction("none");
      }, 500); // Wait for Dialog exit animation
      return () => clearTimeout(timer);
    }
  }, [isOpen]);

  const currentMember = findCurrentTenantMember(members, user?.id);
  const isAdmin = currentMember?.role === "admin" || currentMember?.role === "owner";

  // Initial cards animation
  useEffect(() => {
    if (isOpen && activeAction === "none") {
      gsap.fromTo(
        ".action-card",
        { y: 30, opacity: 0, scale: 0.9 },
        { y: 0, opacity: 1, scale: 1, stagger: 0.1, duration: 0.5, ease: E.expo, delay: 0.1 }
      );
    }
  }, [isOpen, activeAction]);

  // Smooth height transition and form entrance
  useEffect(() => {
    if (!contentWrapperRef.current) return;

    // Animate height to match content
    gsap.to(contentWrapperRef.current, {
      height: "auto",
      duration: 0.5,
      ease: E.expo,
      overwrite: true
    });

    if (activeAction !== "none" && formsRef.current) {
      gsap.fromTo(formsRef.current,
        { y: 20, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.4, ease: E.expo, delay: 0.1 }
      );
    }
  }, [activeAction]);

  const handleActionSelect = (type: ActionType) => {
    const wrapper = contentWrapperRef.current;
    const currentHeight = wrapper?.scrollHeight ?? 0;

    gsap.to(".action-card", {
      y: -20,
      opacity: 0,
      stagger: 0.05,
      duration: 0.25,
      ease: E.quint,
      onComplete: () => {
        if (wrapper) gsap.set(wrapper, { height: currentHeight });
        setActiveAction(type);
      }
    });
  };

  const handleBack = () => {
    const wrapper = contentWrapperRef.current;
    const currentHeight = wrapper?.scrollHeight ?? 0;

    if (formsRef.current) {
      gsap.to(formsRef.current, {
        y: 20,
        opacity: 0,
        duration: 0.25,
        ease: E.quint,
        onComplete: () => {
          if (wrapper) gsap.set(wrapper, { height: currentHeight });
          setActiveAction("none");
        }
      });
    } else {
      if (wrapper) gsap.set(wrapper, { height: currentHeight });
      setActiveAction("none");
    }
  };

  const resetAndClose = () => {
    close();
  };

  const handleSuccess = () => {
    toast.success(t("quickAction.toast.success"));
    if (onSuccess) onSuccess();
    resetAndClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && resetAndClose()}>
      <DialogContent
        className={cn(
          "rounded-[3rem] border-none shadow-2xl p-0 overflow-hidden bg-background/95 backdrop-blur-2xl transition-all duration-500 ease-in-out dark:bg-card/95",
          activeAction === "none" ? "max-w-2xl" : "max-w-4xl"
        )}
      >
        <div className="p-8 md:p-10">
          <DialogHeader className="mb-8">
            <div className="flex items-center justify-between">
              <div className="w-12">
                {activeAction !== "none" && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleBack}
                    className="rounded-2xl h-12 w-12 p-0 bg-background/50 hover:bg-background border border-primary/5 hover:border-primary/20 transition-all dark:bg-card/50 dark:hover:bg-card"
                  >
                    <ChevronLeft className="h-6 w-6" />
                  </Button>
                )}
              </div>
              <div className="flex-1 text-center">
                <DialogTitle className="text-2xl md:text-3xl font-heading font-black tracking-tight bg-gradient-to-br from-foreground to-muted-foreground dark:from-foreground dark:to-muted-foreground bg-clip-text text-transparent">
                  {activeAction === "none" && t("quickAction.title")}
                  {activeAction === "expense" && t("quickAction.expense.title")}
                  {activeAction === "member" && t("quickAction.member.title")}
                  {activeAction === "topup" && t("quickAction.topup.title")}
                  {activeAction === "transfer" && t("quickAction.transfer.title")}
                </DialogTitle>
                <DialogDescription className="font-bold text-xs md:text-sm text-muted-foreground dark:text-muted-foreground mt-1">
                  {activeAction === "none" && t("quickAction.desc")}
                  {activeAction === "expense" && t("quickAction.expense.desc")}
                  {activeAction === "member" && t("quickAction.member.desc")}
                  {activeAction === "topup" && t("quickAction.topup.desc")}
                  {activeAction === "transfer" && t("quickAction.transfer.desc")}
                </DialogDescription>
              </div>
              <div className="w-12" />
            </div>
          </DialogHeader>

          <div ref={contentWrapperRef} className="relative overflow-hidden">
            {activeAction === "none" && (
              <div className={cn(
                "grid gap-4 pb-2",
                isAdmin ? "grid-cols-1 md:grid-cols-4" : "grid-cols-1 md:grid-cols-2"
              )}>
                <button
                  onClick={() => handleActionSelect("expense")}
                  className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-card border border-primary/10 p-5 text-left hover:border-primary/30 hover:shadow-xl hover:shadow-primary/10 transition-all duration-300 dark:bg-card/50"
                >
                  <div className="h-10 w-10 rounded-xl bg-primary/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                    <PlusCircle className="h-5 w-5 text-primary" />
                  </div>
                  <p className="font-black text-base leading-tight mb-1">{t("quickAction.expense.cardTitle")}</p>
                  <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.expense.cardDesc")}</p>
                  <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                </button>

                <button
                  onClick={() => handleActionSelect("transfer")}
                  className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-card border border-violet-500/10 p-5 text-left hover:border-violet-500/30 hover:shadow-xl hover:shadow-violet-500/10 transition-all duration-300 dark:bg-card/50"
                >
                  <div className="h-10 w-10 rounded-xl bg-violet-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                    <Send className="h-5 w-5 text-violet-600 dark:text-violet-400" />
                  </div>
                  <p className="font-black text-base leading-tight mb-1">{t("quickAction.transfer.cardTitle")}</p>
                  <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.transfer.cardDesc")}</p>
                  <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                </button>

                {isAdmin && (
                  <button
                    onClick={() => handleActionSelect("topup")}
                    className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-card border border-accent/10 p-5 text-left hover:border-accent/30 hover:shadow-xl hover:shadow-accent/10 transition-all duration-300 dark:bg-card/50"
                  >
                    <div className="h-10 w-10 rounded-xl bg-accent/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                      <Wallet className="h-5 w-5 text-accent" />
                    </div>
                    <p className="font-black text-base leading-tight mb-1">{t("quickAction.topup.cardTitle")}</p>
                    <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.topup.cardDesc")}</p>
                    <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                  </button>
                )}

                {isAdmin && (
                  <button
                    onClick={() => handleActionSelect("member")}
                    className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-card border border-amber-500/10 p-5 text-left hover:border-amber-500/30 hover:shadow-xl hover:shadow-amber-500/10 transition-all duration-300 dark:bg-card/50"
                  >
                    <div className="h-10 w-10 rounded-xl bg-amber-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                      <UserPlus className="h-5 w-5 text-amber-600 dark:text-amber-400" />
                    </div>
                    <p className="font-black text-base leading-tight mb-1">{t("quickAction.member.cardTitle")}</p>
                    <p className="text-[10px] text-muted-foreground font-medium">{t("quickAction.member.cardDesc")}</p>
                    <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                  </button>
                )}
              </div>
            )}

            {activeAction !== "none" && (
              <div ref={formsRef} className="max-h-[70vh] overflow-y-auto px-1 opacity-0 translate-y-4">
                {activeAction === "expense" && (
                  <div className="pb-4">
                    {isMembersLoading ? (
                      <div className="flex flex-col items-center justify-center py-16 space-y-4">
                        <Loader2 className="h-8 w-8 animate-spin text-primary opacity-50" />
                        <p className="text-xs font-bold text-muted-foreground animate-pulse">Loading members...</p>
                      </div>
                    ) : (
                      <CashOutForm
                        tenantId={tenantId || ""}
                        members={members}
                        onCancel={handleBack}
                        onSubmit={async (data) => {
                          if (!tenantId) return;
                          if (!currentMember) {
                            toast.error(t("quickAction.toast.notMember"));
                            return;
                          }
                          await cashOutApi.create(tenantId, data as Parameters<typeof cashOutApi.create>[1]);
                          handleSuccess();
                        }}
                        submitLabel={t("quickAction.expense.submit")}
                      />
                    )}
                  </div>
                )}

                {activeAction === "topup" && (
                  <div className="py-2 pb-6">
                    {isMembersLoading ? (
                      <div className="flex flex-col items-center justify-center py-16 space-y-4">
                        <Loader2 className="h-8 w-8 animate-spin text-accent opacity-50" />
                        <p className="text-xs font-bold text-muted-foreground animate-pulse">Fetching members...</p>
                      </div>
                    ) : (
                      <TransactionForm
                        tenantId={tenantId || ""}
                        mode="topup"
                        onSuccess={handleSuccess}
                        members={members}
                        currentMember={currentMember}
                      />
                    )}
                  </div>
                )}

                {activeAction === "transfer" && (
                  <div className="py-2 pb-6">
                    {isMembersLoading ? (
                      <div className="flex flex-col items-center justify-center py-16 space-y-4">
                        <Loader2 className="h-8 w-8 animate-spin text-accent opacity-50" />
                        <p className="text-xs font-bold text-muted-foreground animate-pulse">Fetching members...</p>
                      </div>
                    ) : (
                      <TransactionForm
                        tenantId={tenantId || ""}
                        mode="transfer"
                        onSuccess={handleSuccess}
                        members={members}
                        currentMember={currentMember}
                      />
                    )}
                  </div>
                )}

                {activeAction === "member" && (
                  <div className="py-2 pb-6">
                    <MemberForm
                      initialData={{ name: "", role: "member" }}
                      title={t("quickAction.member.formTitle")}
                      submitLabel={t("quickAction.member.submit")}
                      onCancel={handleBack}
                      onSubmit={async (data) => {
                        if (!tenantId) return;
                        await memberApi.create(tenantId, data as Parameters<typeof memberApi.create>[1]);
                        handleSuccess();
                      }}
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
