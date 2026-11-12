"use client";

import { useState, useEffect, useRef } from "react";
import { E } from "@/lib/motion/tokens";
import gsap from "gsap";
import { memberApi } from "@/components/members/api/member";
import { toast } from "sonner";
import type { MemberIdentity, MemberResponse } from "@/components/members/types/member";
import { useQuickAction, type ActionType } from "@/components/parts/context/quick-action-context";
import { useLocale } from "@/components/members/context/locale-context";
import { usePrefersReducedMotion } from "@/components/motion/hooks/use-prefers-reduced-motion";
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

  // The wrapper takes the height of whatever it holds. That height is SET,
  // never animated — a height tween re-lays out the dialog on every frame.
  // The reveal is a clip-path wipe, which is compositor-only.
  gsap.set(wrapper, { height: "auto" });
  gsap.fromTo(
    wrapper,
    { clipPath: "inset(0 0 100% 0)" },
    { clipPath: "inset(0 0 0% 0)", duration: 0.5, ease: E.expo, overwrite: true }
  );

  if (activeAction !== "none" && forms) {
    // Explicit end values (not `from`): `from` samples the element's current
    // opacity as its destination, so a rapid second selection while a tween
    // held it at 0 would land invisible. `overwrite` kills the stale tween.
    gsap.fromTo(
      forms,
      { y: 20, opacity: 0 },
      {
        y: 0,
        opacity: 1,
        duration: 0.4,
        ease: E.expo,
        delay: 0.1,
        overwrite: true,
      },
    );
  }
}

function animateActionSelect(
  wrapper: HTMLDivElement | null,
  type: ActionType,
  onSelect: (type: ActionType) => void
) {
  gsap.to(".action-card", {
    y: -20,
    opacity: 0,
    stagger: 0.05,
    duration: 0.25,
    ease: E.quint,
    onComplete: () => {
      // The cards are gone; the form takes the wrapper's natural height.
      if (wrapper) gsap.set(wrapper, { height: "auto" });
      onSelect(type);
    }
  });
}

function animateActionBack(
  wrapper: HTMLDivElement | null,
  forms: HTMLDivElement | null,
  onBack: () => void
) {
  if (forms) {
    gsap.to(forms, {
      y: 20,
      opacity: 0,
      duration: 0.25,
      ease: E.quint,
      onComplete: () => {
        // The form is gone; the cards take the wrapper's natural height.
        if (wrapper) gsap.set(wrapper, { height: "auto" });
        onBack();
      }
    });
  } else {
    if (wrapper) gsap.set(wrapper, { height: "auto" });
    onBack();
  }
}

export function QuickActionOverlay({
  tenantId,
  onSuccess
}: QuickActionOverlayProps) {
  const { t } = useLocale();
  const reduced = usePrefersReducedMotion();
  const { isOpen, close, activeType } = useQuickAction();
  const [activeAction, setActiveAction] = useState<ActionType>("none");
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [caller, setCaller] = useState<MemberIdentity | null>(null);
  const [isMembersLoading, setIsMembersLoading] = useState(false);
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
    // A previous tenant's roster/caller must never leak into the next one.
    setMembers([]);
    setCaller(null);
    if (isOpen) {
      setIsMembersLoading(true);
    }
  }

  useEffect(() => {
    if (!isOpen || !tenantId) return;
    let cancelled = false;
    // The pickers need every member, and the caller's role must not depend on
    // them being on the first page: `me` resolves both without paging.
    Promise.allSettled([memberApi.listAll(tenantId), memberApi.me(tenantId)])
      .then(([allMembers, me]) => {
        if (cancelled) return;
        if (allMembers.status === "fulfilled") setMembers(allMembers.value);
        if (me.status === "fulfilled") setCaller(me.value);
      })
      .finally(() => {
        if (!cancelled) setIsMembersLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, tenantId]);

  // Reset local state when modal is closed
  useEffect(() => {
    if (!isOpen) {
      const timer = setTimeout(() => {
        setActiveAction("none");
      }, 500); // Wait for Dialog exit animation
      return () => clearTimeout(timer);
    }
  }, [isOpen]);

  const currentMember = caller;
  const isAdmin = currentMember?.role === "admin" || currentMember?.role === "owner";

  // Initial cards animation
  useEffect(() => {
    if (reduced) return;
    animateActionCards(isOpen, activeAction);
  }, [isOpen, activeAction, reduced]);

  // Smooth height transition and form entrance
  useEffect(() => {
    if (reduced) {
      // No motion: the wrapper takes the natural height of its content and
      // the form stays visible. Clear any transform/clip a previous animated
      // pass may have left behind when the preference flips mid-session.
      if (contentWrapperRef.current) {
        gsap.set(contentWrapperRef.current, { height: "auto", clipPath: "none" });
      }
      if (formsRef.current) {
        gsap.set(formsRef.current, { clearProps: "opacity,transform" });
      }
      return;
    }
    animateContentHeight(contentWrapperRef.current, formsRef.current, activeAction);
  }, [activeAction, reduced]);

  const handleActionSelect = (type: ActionType) => {
    if (reduced) {
      setActiveAction(type);
      return;
    }
    animateActionSelect(contentWrapperRef.current, type, setActiveAction);
  };

  const handleBack = () => {
    if (reduced) {
      setActiveAction("none");
      return;
    }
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
