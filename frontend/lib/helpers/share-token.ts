// Per-tenant share_token storage. The same UUID gates the iCal feed AND
// the share portal so a single admin rotation invalidates every
// public-by-URL surface for this tenant.
//
// The share_token IS the share link — it lives in the URL by design and
// must NOT be stripped. Internal navigation keeps the token in the URL.
// We still mirror it to localStorage + cookie so non-share pages (e.g.
// `/share/dashboard` after verify) can re-read it without forcing the URL
// to carry it across every navigation.

const KEY_PREFIX = "cp:share:";
const COOKIE_PREFIX = "cp_share_";

function lsKey(tenantId: string): string {
  return `${KEY_PREFIX}${tenantId}`;
}

function cookieKey(tenantId: string): string {
  return `${COOKIE_PREFIX}${tenantId}`;
}

function writeCookie(tenantId: string, token: string): void {
  if (typeof document === "undefined") return;
  // 1 year. SameSite=Lax: cookie sent on same-site navigation including
  // soft-nav. Secure flag omitted so http://localhost works in dev.
  document.cookie = `${cookieKey(tenantId)}=${encodeURIComponent(
    token,
  )}; path=/; max-age=31536000; SameSite=Lax`;
}

function readCookie(tenantId: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${cookieKey(tenantId)}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

function clearCookie(tenantId: string): void {
  if (typeof document === "undefined") return;
  document.cookie = `${cookieKey(tenantId)}=; path=/; max-age=0; SameSite=Lax`;
}

export function getShareToken(tenantId: string): string | null {
  // localStorage first (fast); cookie as fallback when localStorage is
  // unavailable (private mode, quota, SSR).
  if (typeof window !== "undefined") {
    try {
      const v = window.localStorage.getItem(lsKey(tenantId));
      if (v) return v;
    } catch {
      /* fall through to cookie */
    }
  }
  return readCookie(tenantId);
}

export function setShareToken(tenantId: string, token: string): void {
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(lsKey(tenantId), token);
    } catch {
      /* localStorage unavailable — cookie is the backup */
    }
  }
  writeCookie(tenantId, token);
}

export function clearShareToken(tenantId: string): void {
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(lsKey(tenantId));
    } catch {
      /* ignore */
    }
  }
  clearCookie(tenantId);
}

// Read ?share_token=<uuid> from the current URL and cache it for non-share
// pages. Does NOT strip the URL — the token is the share link itself and
// must stay visible so re-navigation (back button, refresh, bookmark) keeps
// working without re-issuing the link.
//
// ``token`` is the caller's already-parsed value (the app router's
// ``useSearchParams``), which is the authoritative source on the client.
// When it is omitted the raw ``window.location.search`` is read as a
// fallback.
export function captureShareTokenFromUrl(
  tenantId: string,
  token?: string | null,
): string | null {
  let value = token ?? null;
  if (!value && typeof window !== "undefined") {
    const params = new URLSearchParams(window.location.search);
    value = params.get("share_token");
  }
  if (!value) return null;
  setShareToken(tenantId, value);
  return value;
}
