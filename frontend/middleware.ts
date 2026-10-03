import { NextRequest, NextResponse } from "next/server";

// Edge-layer checks (cheap, no DB / no JWT signature verification):
//   1. Auth gating — `(app)` route tree + `/profile` requires a `token`
//      cookie. Presence only; backend still re-verifies on every request.
//      This stops anonymous SSR from rendering nav chrome + copy + page
//      metadata, and prevents route-tree enumeration.
//   2. Legacy redirects — `/t/{tenantId}/members/{memberId}/edit` is now
//      a slide-over on `/members`, opened via `?edit={memberId}`.
export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Legacy edit URL → members list with slide-over query param.
  const editMatch = pathname.match(/^\/t\/([^/]+)\/members\/([^/]+)\/edit$/);
  if (editMatch) {
    const [, tenantId, memberId] = editMatch;
    const url = request.nextUrl.clone();
    url.pathname = `/t/${tenantId}/members`;
    url.search = `?edit=${memberId}`;
    return NextResponse.redirect(url);
  }

  // Auth gating. Only run for `(app)` and `/profile` — leave `(public)`
  // and `(auth)` groups alone so login / register / share / join / onboard
  // work without a cookie.
  //
  // `/t/<id>/share` (the portal landing) is gated server-side by share_token,
  // not by the `token` cookie — anonymous visitors with a share link must
  // reach it. Subpaths like `/t/<id>/share/pin`, `/share/dashboard`, and
  // `/share/events/<id>` are behind the auth gate: the PIN page collects
  // credentials after register, the dashboard/events pages require a logged-in
  // user with tenant membership.
  const isShareLanding = /^\/t\/[^/]+\/share\/?$/.test(pathname);
  const needsAuth =
    (pathname.startsWith("/t/") && !isShareLanding) ||
    pathname === "/profile";
  if (needsAuth && !request.cookies.get("token")) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = "/login";
    loginUrl.search = `?next=${encodeURIComponent(pathname + request.nextUrl.search)}`;
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  // Skip Next.js internals and static assets.
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
