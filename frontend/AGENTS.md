<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# Frontend

Start with [`docs/architecture/frontend.md`](../docs/architecture/frontend.md);
event/notification behavior is in [`docs/domain/`](../docs/domain/).

## Non-negotiables

- `lib/api` is the only place that performs HTTP; an ad-hoc `fetch` in a page
  or component is a contract violation.
- Feature code lives under `components/<feature>/{api,types,ui,parts,hooks}`;
  `lib/` holds only what several features share.
- Type contracts mirror backend schemas field for field (`snake_case`).
- Barrels use explicit named re-exports, never `export *`.
- `middleware.ts` checks the token cookie's presence only; the backend
  re-verifies. Share portal and PIN routes stay exempt.
- Motion uses `lib/motion` tokens and reverts every GSAP context.

## Verify

`cd frontend && bun test`, `bun run lint`, `bunx tsc --noEmit`, `bun run build`.
