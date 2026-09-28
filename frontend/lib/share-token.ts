// Per-tenant share_token storage. The same UUID gates the iCal feed AND the
// ghost portal so a single admin rotation invalidates every public-by-URL
// surface for this tenant.

const KEY_PREFIX = "cp:share:";

function key(tenantId: string): string {
  return `${KEY_PREFIX}${tenantId}`;
}

export function getShareToken(tenantId: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(key(tenantId));
  } catch {
    return null;
  }
}

export function setShareToken(tenantId: string, token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(key(tenantId), token);
  } catch {
    /* localStorage unavailable — ignore */
  }
}

export function clearShareToken(tenantId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(key(tenantId));
  } catch {
    /* ignore */
  }
}

// Pull ?share_token=<uuid> from the current URL, store it, and strip the param
// so internal navigation can re-use the cached value without exposing it.
export function captureShareTokenFromUrl(tenantId: string): string | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  const token = params.get("share_token");
  if (!token) return null;
  setShareToken(tenantId, token);
  params.delete("share_token");
  const next =
    window.location.pathname +
    (params.toString() ? `?${params.toString()}` : "") +
    window.location.hash;
  window.history.replaceState({}, "", next);
  return token;
}
