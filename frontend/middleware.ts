import { NextRequest, NextResponse } from "next/server";

// Edge-layer checks (cheap, no DB / no JWT signature verification):
//   1. Auth gating — `(app)` route tree + `/profile` requires a `token`
//      cookie. Presence only; backend still re-verifies on every request.
//      This stops anonymous SSR from rendering nav chrome + copy + page
//      metadata, and prevents route-tree enumeration.
//      The cookie may hold an access token that already expired — the client
//      refreshes it on the first 401 — but it must outlive the browser
//      session (30-day `Max-Age`, see `writeSessionCookie`) or a valid
//      refresh token in localStorage is unreachable from here. When the
//      cookie is missing anyway, `/login?next=…` recovers the stored session.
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

  // Deep-link: `/members/new` opens the create slide-over on the list.
  // Same pattern as `?edit=` above — keeps the create flow a single
  // surface (the side panel) instead of a dedicated full-page form.
  const newMatch = pathname.match(/^\/t\/([^/]+)\/members\/new$/);
  if (newMatch) {
    const [, tenantId] = newMatch;
    const url = request.nextUrl.clone();
    url.pathname = `/t/${tenantId}/members`;
    url.search = "?new=1";
    return NextResponse.redirect(url);
  }

  // A signed-in reader has no use for the marketing page. Redirect before
  // the landing route is rendered so they never download its scroll/canvas
  // bundle; `/t/new` is the group picker between sign-in and a tenant.
  if (pathname === "/" && request.cookies.get("token")) {
    const groupsUrl = request.nextUrl.clone();
    groupsUrl.pathname = "/t/new";
    groupsUrl.search = "";
    return NextResponse.redirect(groupsUrl);
  }

  // Auth gating. Only run for `(app)` and `/profile` — leave `(public)`
  // and `(auth)` groups alone so login / register / share landing work
  // without a cookie.
  //
  // `/t/<id>/share` (the portal landing) and `/t/<id>/share/pin` (the
  // PIN sign-in) are gated server-side by share_token, not by the `token`
  // cookie — anonymous visitors with a share link must reach both. The
  // PIN page mints the session itself (`POST /api/auth/ghost-login`),
  // so requiring a cookie here would strand the visitor on /login.
  const isShareLanding = /^\/t\/[^/]+\/share\/?$/.test(pathname);
  const isSharePin = /^\/t\/[^/]+\/share\/pin\/?$/.test(pathname);
  const needsAuth =
    (pathname.startsWith("/t/") && !isShareLanding && !isSharePin) ||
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
