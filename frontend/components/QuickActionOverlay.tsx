"use client";

import { useState, useEffect, useRef } from "react";
import { E } from "@/lib/motion/tokens";
import gsap from "gsap";
import { memberApi } from "@/components/members/api/member";
import { toast } from "sonner";
import { useAuth } from "@/components/cash-out/context/auth";
import { findCurrentTenantMember } from "@/components/cash-out/helpers/tenant-member";
import type { MemberResponse } from "@/components/members/types/member";
import { useQuickAction, type ActionType } from "@/components/parts/context/quick-action-context";
import { useLocale } from "@/components/members/context/locale-context";
import { QuickActionOverlayDialog } from "@/components/parts/QuickActionOverlayDialog";


interface QuickActionOverlayProps {
  tenantId?: string;
  onSuccess?: () => void;
}

function animateActionCards(isOpen: boolean, activeAction: ActionType) {
  if (isOpen && activeAction === "none") {
    gsap.fromTo(
      ".action-card",
      { y: 30, opacity: 0, scale: 0.9 },
      { y: 0, opacity: 1, scale: 1, stagger: 0.1, duration: 0.5, ease: E.expo, delay: 0.1 }
    );
  }
}

function animateContentHeight(
  wrapper: HTMLDivElement | null,
  forms: HTMLDivElement | null,
  activeAction: ActionType
) {
  if (!wrapper) return;

  // Animate height to match content
  gsap.to(wrapper, {
    height: "auto",
    duration: 0.5,
    ease: E.expo,
    overwrite: true
  });

  if (activeAction !== "none" && forms) {
    gsap.fromTo(forms,
      { y: 20, opacity: 0 },
      { y: 0, opacity: 1, duration: 0.4, ease: E.expo, delay: 0.1 }
    );
  }
}

function animateActionSelect(
  wrapper: HTMLDivElement | null,
  type: ActionType,
  onSelect: (type: ActionType) => void
) {
  const currentHeight = wrapper?.scrollHeight ?? 0;

  gsap.to(".action-card", {
    y: -20,
    opacity: 0,
    stagger: 0.05,
    duration: 0.25,
    ease: E.quint,
    onComplete: () => {
      if (wrapper) gsap.set(wrapper, { height: currentHeight });
      onSelect(type);
    }
  });
}

function animateActionBack(
  wrapper: HTMLDivElement | null,
  forms: HTMLDivElement | null,
  onBack: () => void
) {
  const currentHeight = wrapper?.scrollHeight ?? 0;

  if (forms) {
    gsap.to(forms, {
      y: 20,
      opacity: 0,
      duration: 0.25,
      ease: E.quint,
      onComplete: () => {
        if (wrapper) gsap.set(wrapper, { height: currentHeight });
        onBack();
      }
    });
  } else {
    if (wrapper) gsap.set(wrapper, { height: currentHeight });
    onBack();
  }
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
    animateActionCards(isOpen, activeAction);
  }, [isOpen, activeAction]);

  // Smooth height transition and form entrance
  useEffect(() => {
    animateContentHeight(contentWrapperRef.current, formsRef.current, activeAction);
  }, [activeAction]);

  const handleActionSelect = (type: ActionType) => {
    animateActionSelect(contentWrapperRef.current, type, setActiveAction);
  };

  const handleBack = () => {
    animateActionBack(contentWrapperRef.current, formsRef.current, () => setActiveAction("none"));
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
    <QuickActionOverlayDialog
      isOpen={isOpen}
      activeAction={activeAction}
      isAdmin={isAdmin}
      tenantId={tenantId}
      members={members}
      currentMember={currentMember}
      isMembersLoading={isMembersLoading}
      t={t}
      contentWrapperRef={contentWrapperRef}
      formsRef={formsRef}
      onSelect={handleActionSelect}
      onBack={handleBack}
      onSuccess={handleSuccess}
      onClose={resetAndClose}
    />
  );
}
