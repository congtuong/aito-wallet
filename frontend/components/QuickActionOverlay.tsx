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
import { Button } from "@/components/ui/button";
import {
  PlusCircle,
  UserPlus,
  Wallet,
  X,
  ArrowRight,
  ChevronLeft,
  Loader2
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


interface QuickActionOverlayProps {
  tenantId?: string;
  onSuccess?: () => void;
}

export function QuickActionOverlay({
  tenantId,
  onSuccess
}: QuickActionOverlayProps) {
  const { isOpen, close, activeType } = useQuickAction();
  const [activeAction, setActiveAction] = useState<ActionType>("none");
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [isMembersLoading, setIsMembersLoading] = useState(false);
  const { user } = useAuth();
  const formsRef = useRef<HTMLDivElement>(null);
  const contentWrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isOpen) {
      if (!tenantId) return;
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setIsMembersLoading(true);
      memberApi.list(tenantId)
        .then((data) => setMembers(data.items))
        .catch(console.error)
        .finally(() => setIsMembersLoading(false));

      // Set initial action if provided via context
      if (activeType !== "none") {
        setActiveAction(activeType);
      }
    } else {
      setActiveAction("none");
    }
  }, [isOpen, tenantId, activeType]);

  const currentMember = findCurrentTenantMember(members, user?.id);

  // Initial cards animation
  useEffect(() => {
    if (isOpen && activeAction === "none") {
      gsap.fromTo(
        ".action-card",
        { y: 30, opacity: 0, scale: 0.9 },
        { y: 0, opacity: 1, scale: 1, stagger: 0.1, duration: 0.5, ease: "power4.out", delay: 0.1 }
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
      ease: "power3.inOut",
      overwrite: true
    });

    if (activeAction !== "none" && formsRef.current) {
      gsap.fromTo(formsRef.current,
        { y: 20, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.4, ease: "power3.out", delay: 0.1 }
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
      ease: "power2.in",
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
        ease: "power2.in",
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
    toast.success("Record updated successfully");
    if (onSuccess) onSuccess();
    resetAndClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && resetAndClose()}>
      <DialogContent
        className={cn(
          "rounded-[3rem] border-none shadow-2xl p-0 overflow-hidden bg-slate-50/95 backdrop-blur-2xl transition-all duration-500 ease-in-out",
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
                    className="rounded-2xl h-12 w-12 p-0 bg-white/50 hover:bg-white border border-primary/5 hover:border-primary/20 transition-all"
                  >
                    <ChevronLeft className="h-6 w-6" />
                  </Button>
                )}
              </div>
              <div className="flex-1 text-center">
                <DialogTitle className="text-2xl md:text-3xl font-heading font-black tracking-tight bg-gradient-to-br from-slate-900 to-slate-600 bg-clip-text text-transparent">
                  {activeAction === "none" && "Quick Actions"}
                  {activeAction === "expense" && "New Expense"}
                  {activeAction === "member" && "Add New Member"}
                  {activeAction === "topup" && "Record Top-up"}
                </DialogTitle>
                <DialogDescription className="font-bold text-xs md:text-sm text-slate-500 mt-1">
                  {activeAction === "none" && "What would you like to record today?"}
                  {activeAction === "expense" && "Split an expense across group members."}
                  {activeAction === "member" && "Add a new ghost or registered member."}
                  {activeAction === "topup" && "Record money received from a member."}
                </DialogDescription>
              </div>
              <div className="w-12" />
            </div>
          </DialogHeader>

          <div ref={contentWrapperRef} className="relative overflow-hidden">
            {activeAction === "none" && (
              <div className="grid gap-4 grid-cols-1 md:grid-cols-3 pb-2">
                <button
                  onClick={() => handleActionSelect("expense")}
                  className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-white border border-primary/5 p-5 text-left hover:border-primary/20 hover:shadow-xl hover:shadow-primary/5 transition-all duration-300"
                >
                  <div className="h-10 w-10 rounded-xl bg-primary/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                    <PlusCircle className="h-5 w-5 text-primary" />
                  </div>
                  <p className="font-black text-base leading-tight mb-1">Split Expense</p>
                  <p className="text-[10px] text-muted-foreground font-medium">Courts, shuttles, etc.</p>
                  <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                </button>

                <button
                  onClick={() => handleActionSelect("topup")}
                  className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-white border border-primary/5 p-5 text-left hover:border-primary/20 hover:shadow-xl hover:shadow-primary/5 transition-all duration-300"
                >
                  <div className="h-10 w-10 rounded-xl bg-emerald-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                    <Wallet className="h-5 w-5 text-emerald-500" />
                  </div>
                  <p className="font-black text-base leading-tight mb-1">Record Top-up</p>
                  <p className="text-[10px] text-muted-foreground font-medium">Payments from members.</p>
                  <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                </button>

                <button
                  onClick={() => handleActionSelect("member")}
                  className="action-card opacity-0 translate-y-4 group relative h-40 rounded-[2rem] bg-white border border-primary/5 p-5 text-left hover:border-primary/20 hover:shadow-xl hover:shadow-primary/5 transition-all duration-300"
                >
                  <div className="h-10 w-10 rounded-xl bg-blue-500/10 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                    <UserPlus className="h-5 w-5 text-blue-500" />
                  </div>
                  <p className="font-black text-base leading-tight mb-1">Add Member</p>
                  <p className="text-[10px] text-muted-foreground font-medium">Invite or ghost member.</p>
                  <ArrowRight className="absolute bottom-5 right-5 h-4 w-4 opacity-0 group-hover:opacity-100 group-hover:translate-x-1 transition-all" />
                </button>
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
                            toast.error("You must be a member of this group to split expenses");
                            return;
                          }
                          await cashOutApi.create(tenantId, currentMember.id, data as Parameters<typeof cashOutApi.create>[2]);
                          handleSuccess();
                        }}
                        submitLabel="Confirm Split"
                      />
                    )}
                  </div>
                )}

                {activeAction === "topup" && (
                  <div className="py-2 pb-6">
                    {isMembersLoading ? (
                      <div className="flex flex-col items-center justify-center py-16 space-y-4">
                        <Loader2 className="h-8 w-8 animate-spin text-emerald-500 opacity-50" />
                        <p className="text-xs font-bold text-muted-foreground animate-pulse">Fetching members...</p>
                      </div>
                    ) : (
                      <TransactionForm
                        tenantId={tenantId || ""}
                        mode="topup"
                        onSuccess={handleSuccess}
                        members={members}
                      />
                    )}
                  </div>
                )}

                {activeAction === "member" && (
                  <div className="py-2 pb-6">
                    <MemberForm
                      initialData={{ name: "", role: "member" }}
                      title="Add New Member"
                      submitLabel="Add Member"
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
