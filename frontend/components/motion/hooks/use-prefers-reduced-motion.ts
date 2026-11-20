"use client";
import { useSyncExternalStore } from "react";

import { subscribeToMediaQuery } from "@/lib/hooks/media-query-list";

// motion-craft §8: required for every animated build
function subscribe(callback: () => void): () => void {
  return subscribeToMediaQuery("(prefers-reduced-motion: reduce)", callback);
}

function getSnapshot(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function getServerSnapshot(): boolean {
  return false;
}

export function usePrefersReducedMotion(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
