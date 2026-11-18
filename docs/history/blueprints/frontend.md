# Frontend Blueprint

> Historical snapshot. Authority: `docs/architecture/frontend.md`.

## Overview

The CourtPay frontend: a Next.js 16 / React 19 single-page application. This directory holds the framework wiring — the build configuration, the edge middleware, the test bootstrap — and the three subtrees that carry the application itself:

- `app/` — the App Router tree: the route groups (`(app)` for the signed-in product, `(auth)` for sign-in and registration, `(public)` for the group's shared link), the route handlers, and the tenant-scoped pages.
- `components/` — the React component tree, organised by feature. Each feature owns its own `api/`, `types/`, `ui/` and `helpers/`.
- `lib/` — the shared layer: the typed HTTP client, the type contracts, the React contexts, the locale engine, the motion tokens and the design-system primitives.

The organising rule is **domain ownership**: a module used by a single feature belongs to that feature; only what several features share lives in `lib/`.

## Interface

- `middleware.ts` — the edge-layer gate. Two jobs, both cheap enough for the edge: it redirects the legacy `/members/{memberId}/edit` and `/members/new` URLs onto the members list, and it keeps the authenticated `(app)` tree and `/profile` behind a `token` cookie. The cookie's presence is checked, never its validity — the backend re-verifies on every request. The share portal (`/t/{id}/share`) and the PIN page (`/t/{id}/share/pin`) are deliberately exempt: an anonymous visitor with a group link must reach both, and the PIN page mints the session itself.
- `next.config.ts` — the Next configuration. `output: 'standalone'` produces a self-contained server bundle for the container image.
- `setup-tests.ts` — the bun-test bootstrap. Installs JSDOM globals, the jest compatibility polyfill, and the shared module mocks (`@/lib/api`, the locale context, the theme context, `next/navigation`, `gsap`).
- `init-dom.ts` / `test-env.ts` — two JSDOM bootstrap variants: one that installs the globals immediately for the test runner, one that exposes them as a prepared environment.
- `dom.test.ts` — the test for that DOM bootstrap.
- `eslint.config.mjs` — the flat ESLint config, extending Next.js core-web-vitals and the TypeScript rules.
- `postcss.config.mjs` — the Tailwind CSS 4 PostCSS plugin.
- `components.json` — the shadcn/ui configuration: the `base-nova` style, RSC support, and the alias roots `@/components` and `@/lib`.
- `package.json` / `tsconfig.json` / `next-env.d.ts` — the package manifest, the strict TypeScript configuration (`@/*` path alias, test files excluded from the app compilation), and Next's generated type declarations.

### Subdirectories

- [app](./app/EGM.md) — the App Router tree: the route groups, the tenant-scoped pages, the share portal and the API route handlers.
- [components](./components/EGM.md) — the React component tree, one package per feature, each owning its own client, types and primitives.
- [lib](./lib/EGM.md) — the shared layer: the HTTP client, the type contracts, the contexts, the locale engine, the motion tokens and the design-system primitives.

## Invariants

- The middleware is a *presence* check, never an authentication. It must not read the token's claims or verify a signature — that is the backend's job, and doing it twice would put the secret key on the edge.
- The share portal routes are exempt from the auth gate. A group link is handed around in group chats; gating it on a cookie would make the link useless for the people it is meant for.
- `lib/api` is the only place the frontend performs HTTP. An ad-hoc `fetch` in a page or a component is a contract violation — use the domain client.
- A module used by one feature belongs to that feature. `lib/` holds only what several features share.
- The type contracts mirror the backend schemas field for field, in snake_case. A rename on either side is a breaking change to both.
- The barrels use explicit named re-exports, never `export *`, so each package's public surface stays an explicit, reviewable list.
- Motion timing comes from the `lib/motion` tokens. Easings are cubic-bezier strings — `linear`, `bounce` and `elastic` are banned — and every GSAP context is reverted on cleanup.
- UI primitives are themed exclusively through CSS custom properties; switching the theme must not require re-rendering a primitive.
- The locale engine is synchronous and pure. A missing key falls back to `en`, then to the key string; it never throws.

## Side Effects

- `middleware.ts` runs on every request that matches its matcher: it may issue a redirect (a network response) and it reads the `token` cookie.
- `setup-tests.ts` mutates the global scope of the test process — installing `window`, `document`, `navigator` and the module mocks. It is test-only and never loaded by the application.
- The build configuration affects the container image (`output: 'standalone'`) and the CSS pipeline (Tailwind through PostCSS).
- The feature packages perform the network and browser-storage side effects; see the child contracts for the detail.

## Verification

- Run: `cd frontend && bun test`
