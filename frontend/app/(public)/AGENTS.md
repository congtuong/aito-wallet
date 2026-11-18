# Public route group — binding rules

These pages are reachable without an account (share portal, PIN, landing).

- **Never import `AuthProvider`** (or require a session) in this group.
- The share token is the authorization primitive: it is never logged, never
  stored in `localStorage`, and only round-trips through the URL/cookie.
- Use the share helpers for portal data; do not call `tenantApi` from here.
- A "not found" here means the share link expired — never redirect to
  `/login`; that breaks the share flow.
