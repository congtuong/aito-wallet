# Frontend

Next.js 16 / React 19 app under `frontend/`. Framework wiring lives at the
directory root; the product lives in three subtrees.

## Tree

- `app/` — App Router: `(app)` signed-in product, `(auth)` sign-in/registration,
  `(public)` group share link and PIN, `act/[token]` public action
  confirmation, `api/` route handlers.
- `components/` — feature packages (`events`, `cash-out`, `members`,
  `notifications`, `finance`, `copilot`, `landing`, `layouts`, …) each owning
  its `api/`, `types/`, `ui/`, `parts/`.
- `lib/` — shared layer: `lib/api` HTTP client, type contracts, contexts,
  locale engine, motion tokens, design-system primitives.

## Rules

- **`lib/api` is the only place that performs HTTP.** A page or component with
  an ad-hoc `fetch` is a contract violation: use the domain client so auth,
  refresh and the `{ok,data}` envelope stay consistent.
- A module used by one feature belongs to that feature; `lib/` holds only what
  several features share.
- Type contracts mirror backend schemas field for field (`snake_case`); a
  rename on either side is a breaking change to both.
- Barrels use explicit named re-exports, never `export *`.
- `middleware.ts` is a presence check only (token cookie, legacy redirects).
  The share portal and PIN routes are deliberately exempt; the backend
  re-verifies every request.
- Motion comes from `lib/motion` tokens and every GSAP context is reverted;
  primitives are themed only through CSS custom properties.
- The locale engine is synchronous and pure: missing key → `en` → key string.
- **Mobile budget: hidden is not unmounted.** A `hidden`/off-canvas surface
  still mounts hooks, effects and listeners. Gate desktop-only or closed
  surfaces by breakpoint (`useMediaQuery`) and render chat/heavy bodies only
  while open; closed assistant sheets, the desktop rail and the md–xl island
  must not exist in the phone tree. Background pollers pause while the tab is
  hidden, page transitions are skipped on compact viewports, and the glass
  backdrop filters are off below 768px (`globals.css`).
- **The `(public)` group never imports `AuthProvider` or requires a session.**
  The share token is its authorization primitive: never logged, never in
  `localStorage`; portal data goes through the share helpers, not `tenantApi`.
  A 404 there means an expired share link — never redirect to `/login`.

## Surfaces worth knowing

- Event sheet (`components/events`): lifecycle actions, roster, staff-only
  RSVP recording, notify button.
- Notifications (`components/notifications`): bell/list/detail, action
  handlers, and the settlement card for closed bills.
- Share portal (`components/share`): member-facing portal with views
  `/t/{tenant}/share/{overview,expenses,payments,settle,events,members,notifications}`;
  `/share/events/{id}` keeps the event id and opens the detail.
- Public action page `app/act/[token]`: preview → one-shot confirm; every
  backend action id needs a label here.

## Tests

- `cd frontend && bun test` (JSDOM bootstrap in `setup-tests.ts`).
- `bun run lint`, `bunx tsc --noEmit`, `bun run build` before shipping.
