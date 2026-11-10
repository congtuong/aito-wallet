import type React from "react";
import gsap from "gsap";
import { E } from "@/lib/motion/tokens";

/**
 * Desktop panel width + content slide animation.
 */
export function animateDesktopPanel(
  desktopPanelRef: React.RefObject<HTMLDivElement | null>,
  desktopContentRef: React.RefObject<HTMLDivElement | null>,
  isOpen: boolean,
  reduced: boolean,
) {
  if (!desktopPanelRef.current) {
    return;
  }

  // The panel's WIDTH is a layout property, so it is not animated by GSAP
  // here — the element carries a CSS width transition (see
  // `CopilotDesktopPanel`) and GSAP only drives the content's opacity/x,
  // which are compositor-only transforms.

  if (!desktopContentRef.current) {
    return;
  }

  if (reduced) {
    // Skip the tween and apply the end state directly.
    gsap.set(desktopContentRef.current, isOpen ? { opacity: 1, x: 0 } : { opacity: 0, x: 12 });
    return;
  }

  if (isOpen) {
    gsap.fromTo(
      desktopContentRef.current,
      { opacity: 0, x: 20 },
      { opacity: 1, x: 0, duration: 0.28, ease: E.quart, delay: 0.08, overwrite: 'auto' },
    );
  } else {
    gsap.to(desktopContentRef.current, {
      opacity: 0,
      x: 12,
      duration: 0.18,
      ease: E.quint,
      overwrite: 'auto',
    });
  }
}

/**
 * Mobile sheet + backdrop slide animation.
 */
export function animateMobilePanel(
  mobilePanelRef: React.RefObject<HTMLDivElement | null>,
  mobileBackdropRef: React.RefObject<HTMLDivElement | null>,
  isMobileOpen: boolean,
  reduced: boolean,
) {
  if (!mobilePanelRef.current || !mobileBackdropRef.current) {
    return;
  }

  if (reduced) {
    // Skip the tweens and apply the end state directly.
    gsap.set(mobileBackdropRef.current, {
      opacity: isMobileOpen ? 1 : 0,
      pointerEvents: isMobileOpen ? 'auto' : 'none',
    });
    gsap.set(mobilePanelRef.current, {
      xPercent: isMobileOpen ? 0 : 100,
      opacity: isMobileOpen ? 1 : 0.85,
    });
    return;
  }

  if (isMobileOpen) {
    gsap.set(mobileBackdropRef.current, { pointerEvents: 'auto' });
    gsap.to(mobileBackdropRef.current, {
      opacity: 1,
      duration: 0.25,
      ease: E.quart,
      overwrite: 'auto',
    });
    gsap.to(mobilePanelRef.current, {
      xPercent: 0,
      opacity: 1,
      duration: 0.45,
      ease: E.expo,
      overwrite: 'auto',
    });
  } else {
    gsap.to(mobileBackdropRef.current, {
      opacity: 0,
      duration: 0.22,
      ease: E.quint,
      overwrite: 'auto',
      onComplete: () => {
        if (mobileBackdropRef.current) {
          gsap.set(mobileBackdropRef.current, { pointerEvents: 'none' });
        }
      },
    });
    gsap.to(mobilePanelRef.current, {
      xPercent: 100,
      opacity: 0.85,
      duration: 0.25,
      ease: E.quint,
      overwrite: 'auto',
    });
  }
}

/**
 * Idle halo pulse + hover lift for the desktop header sparkles icon.
 */
export function attachHeaderIconHover(
  desktopHeaderIconRef: React.RefObject<HTMLDivElement | null>,
  desktopHeaderHaloRef: React.RefObject<HTMLSpanElement | null>,
  reduced: boolean,
) {
  if (!desktopHeaderIconRef.current || !desktopHeaderHaloRef.current) {
    return;
  }

  const icon = desktopHeaderIconRef.current;
  const halo = desktopHeaderHaloRef.current;

  // Skip the idle pulse when the user prefers reduced motion — an infinite
  // yoyo tween keeps the compositor busy even when nothing is happening.
  const idleTween = reduced
    ? null
    : gsap.to(halo, {
        scale: 1.06,
        opacity: 0.9,
        duration: 1.8,
        repeat: -1,
        yoyo: true,
        ease: 'sine.inOut',
      })

  const handleEnter = () => {
    gsap.to(icon, {
      y: -2,
      scale: 1.04,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
    gsap.to(halo, {
      scale: 1.12,
      opacity: 1,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
  }

  const handleLeave = () => {
    gsap.to(icon, {
      y: 0,
      scale: 1,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
  }

  icon.addEventListener('mouseenter', handleEnter)
  icon.addEventListener('mouseleave', handleLeave)

  return () => {
    idleTween?.kill()
    icon.removeEventListener('mouseenter', handleEnter)
    icon.removeEventListener('mouseleave', handleLeave)
  }
}

interface TiltHoverOptions {
  iconScale: number
  haloScale: number
  haloOpacity: number
  offsetY: number
}

/**
 * Shared hover lift for the halo-wrapped trigger buttons.
 */
export function attachTiltHover(
  triggerRef: React.RefObject<HTMLButtonElement | null>,
  haloRef: React.RefObject<HTMLSpanElement | null>,
  options: TiltHoverOptions,
) {
  if (!triggerRef.current || !haloRef.current) {
    return;
  }

  const trigger = triggerRef.current;
  const halo = haloRef.current;
  const { iconScale, haloScale, haloOpacity, offsetY } = options;

  const handleEnter = () => {
    gsap.to(trigger, {
      y: offsetY,
      scale: iconScale,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
    gsap.to(halo, {
      scale: haloScale,
      opacity: haloOpacity,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
  }

  const handleLeave = () => {
    gsap.to(trigger, {
      y: 0,
      scale: 1,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
    gsap.to(halo, {
      scale: 1,
      opacity: 0.8,
      duration: 0.22,
      ease: E.quart,
      overwrite: 'auto',
    });
  }

  trigger.addEventListener('mouseenter', handleEnter)
  trigger.addEventListener('mouseleave', handleLeave)
  trigger.addEventListener('focus', handleEnter)
  trigger.addEventListener('blur', handleLeave)

  return () => {
    trigger.removeEventListener('mouseenter', handleEnter)
    trigger.removeEventListener('mouseleave', handleLeave)
    trigger.removeEventListener('focus', handleEnter)
    trigger.removeEventListener('blur', handleLeave)
  }
}
