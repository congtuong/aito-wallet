import { NextRequest, NextResponse } from "next/server";

// Redirect legacy routes that were merged into single-page views.
// `/t/{tenantId}/members/{memberId}/edit` is now a slide-over on `/members`,
// opened via `?edit={memberId}`.
export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const match = pathname.match(/^\/t\/([^/]+)\/members\/([^/]+)\/edit$/);
  if (match) {
    const [, tenantId, memberId] = match;
    const url = request.nextUrl.clone();
    url.pathname = `/t/${tenantId}/members`;
    url.search = `?edit=${memberId}`;
    return NextResponse.redirect(url);
  }
  return NextResponse.next();
}

export const config = {
  // Skip Next.js internals and static assets.
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
