/**
 * Parse a pasted invite link into the pair the join endpoint needs.
 *
 * A share link is `/t/{tenantId}/share?share_token={uuid}` on any origin —
 * copied from a chat, it arrives with the host the sender used, so the
 * parser accepts a full URL, a protocol-relative URL or a bare path, and
 * ignores the origin entirely.
 *
 * Anything that is not that shape (an invite code, a random string) returns
 * `null` so the caller can fall back to the invite-code path instead of
 * sending a malformed join request.
 */
export interface ParsedShareLink {
  tenantId: string;
  shareToken: string;
}

const SHARE_PATH = /^\/t\/([^/]+)\/share\/?$/;

export function parseShareLink(raw: string): ParsedShareLink | null {
  const value = raw.trim();
  if (!value || /\s/.test(value)) return null;

  let url: URL;
  try {
    url = new URL(value, "http://courtpay.invalid");
  } catch {
    return null;
  }

  const match = SHARE_PATH.exec(url.pathname);
  if (!match) return null;

  const shareToken = url.searchParams.get("share_token")?.trim();
  if (!shareToken) return null;

  return { tenantId: match[1], shareToken };
}
