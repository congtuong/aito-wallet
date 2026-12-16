"use client";

import { useSyncExternalStore } from "react";
import { getAccessToken } from "@/lib/api/http";

function subscribe(onChange: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener("auth-token-updated", onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener("auth-token-updated", onChange);
    window.removeEventListener("storage", onChange);
  };
}

function getSnapshot(): string | null {
  return getAccessToken();
}

function getServerSnapshot(): string | null {
  return null;
}

/** Reactive view of the current access token, updating when the transport
 *  rotates it after a 401 refresh or another tab replaces the session. */
export function useAccessToken(): string | null {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
